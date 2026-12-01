import logging

from bson import ObjectId
from bson.errors import InvalidId
from django.conf import settings
from django.contrib.auth import login, logout
from django.core.mail import send_mail
from django.db import transaction
from django.middleware.csrf import get_token
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.contact.views import _client_ip
from drpcb.throttles import ScopeThrottle

from .india import STATES
from .models import Address, LoginCode, User
from .serializers import AddressSerializer, OtpRequestSerializer, OtpVerifySerializer, UserSerializer

log = logging.getLogger(__name__)
CONSENT_VERSION = "2026-12"


class OtpIpThrottle(ScopeThrottle):
    scope = "otp"


class OtpVerifyThrottle(ScopeThrottle):
    scope = "otp_verify"


class OtpEmailThrottle(ScopeThrottle):
    """Same limit, keyed by the email address being signed in (stops spraying one inbox)."""

    scope = "otp"

    def get_cache_key(self, request, view):
        email = str(request.data.get("email", "")).strip().lower()
        return self.cache_format % {"scope": "otp-email", "ident": email} if email else None


def _send_code(email: str, code: str) -> None:
    send_mail(
        subject=f"{code} is your Tamric PCBs sign-in code",
        message=(
            f"Your Tamric PCBs sign-in code is {code}\n\n"
            f"It expires in {int(LoginCode.TTL.total_seconds() // 60)} minutes. "
            "If you didn't ask for it, you can ignore this email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
    )


@api_view(["POST"])
@throttle_classes([OtpIpThrottle, OtpEmailThrottle])
def otp_request(request):
    ser = OtpRequestSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    email = ser.validated_data["email"].lower()
    code = LoginCode.issue(email, _client_ip(request))
    try:
        _send_code(email, code)
    except Exception:
        log.exception("failed to send sign-in code")
        return Response({"error": "We couldn't send the email just now. Please try again in a minute."}, status=503)
    # Same response whether or not an account exists.
    return Response({"ok": True, "expires_in": int(LoginCode.TTL.total_seconds())})


BAD_CODE = "That code is wrong or has expired. Check the latest email, or request a new code."


@api_view(["POST"])
@throttle_classes([OtpVerifyThrottle])
def otp_verify(request):
    ser = OtpVerifySerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    email = ser.validated_data["email"].lower()
    code = ser.validated_data["code"]

    with transaction.atomic():
        lc = LoginCode.objects.filter(email=email, used=False).order_by("-created_at").first()
        if lc is None or lc.expired or lc.attempts >= LoginCode.MAX_ATTEMPTS:
            return Response({"error": BAD_CODE}, status=400)
        if lc.code_hash != LoginCode.hash(email, code):
            lc.attempts += 1
            lc.save(update_fields=["attempts"])
            left = LoginCode.MAX_ATTEMPTS - lc.attempts
            msg = BAD_CODE if left <= 0 else f"That code isn't right. {left} attempt{'s' if left != 1 else ''} left."
            return Response({"error": msg}, status=400)

        user = User.objects.filter(email=email).first()
        if user is None:
            if not ser.validated_data["consent"]:
                # Code stays valid so the customer can tick the box and resubmit.
                return Response(
                    {"error": "Please agree to the terms and privacy policy to create your account.", "consent_required": True},
                    status=400,
                )
            user = User.objects.create_user(email, consent_at=timezone.now(), consent_version=CONSENT_VERSION)
        if not user.is_active:
            return Response({"error": "This account is disabled. Please contact us."}, status=403)
        lc.used = True
        lc.save(update_fields=["used"])

    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    get_token(request)  # rotate CSRF token for the new session
    return Response(UserSerializer(user).data)


@api_view(["GET", "PATCH"])
def me(request):
    if not request.user.is_authenticated:
        return Response({"authenticated": False})
    if request.method == "PATCH":
        ser = UserSerializer(request.user, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
    return Response({"authenticated": True, **UserSerializer(request.user).data})


@api_view(["POST"])
def logout_view(request):
    logout(request)
    return Response({"ok": True})


@api_view(["GET"])
def states(request):
    return Response([{"code": c, "name": n} for c, n in sorted(STATES.items(), key=lambda kv: kv[1])])


def _set_default(user, address):
    if address.is_default:
        Address.objects.filter(user=user).exclude(pk=address.pk).update(is_default=False)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def addresses(request):
    if request.method == "POST":
        ser = AddressSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        first = not Address.objects.filter(user=request.user).exists()
        addr = ser.save(user=request.user, is_default=ser.validated_data.get("is_default", False) or first)
        _set_default(request.user, addr)
        return Response(AddressSerializer(addr).data, status=status.HTTP_201_CREATED)
    return Response(AddressSerializer(Address.objects.filter(user=request.user), many=True).data)


@api_view(["PATCH", "DELETE"])
@permission_classes([IsAuthenticated])
def address_detail(request, pk):
    try:
        addr = Address.objects.get(pk=ObjectId(pk), user=request.user)
    except (InvalidId, Address.DoesNotExist):
        raise NotFound() from None
    if request.method == "DELETE":
        addr.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
    ser = AddressSerializer(addr, data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    addr = ser.save()
    _set_default(request.user, addr)
    return Response(AddressSerializer(addr).data)
