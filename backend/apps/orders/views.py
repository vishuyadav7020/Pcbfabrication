from bson import ObjectId
from django.conf import settings
from bson.errors import InvalidId
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.india import STATES
from apps.accounts.models import Address
from apps.catalog.models import SiteSettings
from apps.quotes.models import Quote, Upload
from apps.quotes.storage import get_storage
from apps.quotes.services_catalog import service_of, summary, title
from apps.quotes.views import upload_json

from . import services
from .models import DfmComment, Order, PaymentMethod, PaymentStatus
from .models import OrderStatus as S
from .serializers import CheckoutSerializer, CommentSerializer, TokenUploadSerializer
from .services import CheckoutError
from .workflow import CANCELLABLE, TransitionError, can, transition


def _err(exc: Exception, code=status.HTTP_400_BAD_REQUEST):
    body = {"error": str(exc)}
    if isinstance(exc, CheckoutError):
        body.update(code=exc.code, **exc.extra)
        if exc.code in ("already_ordered", "price_changed", "expired"):
            code = status.HTTP_409_CONFLICT
    return Response(body, status=code)


def _quote_for(user, quote_id, key) -> Quote:
    try:
        q = Quote.objects.select_related("upload", "rate_card").get(pk=ObjectId(str(quote_id)))
    except (InvalidId, Quote.DoesNotExist):
        raise NotFound() from None
    if not (q.owner_id == user.pk or q.check_key(key)):
        raise NotFound()
    return q


def _order_for(user, ref) -> Order:
    try:
        return Order.objects.select_related("upload").get(reference=ref, user=user)
    except Order.DoesNotExist:
        raise NotFound() from None


ADDRESS_KEYS = ("name", "company", "phone", "line1", "line2", "city", "state_code", "pincode", "gstin")


def _with_state(addr: dict) -> dict:
    """Complete address snapshot: optional fields present as "" and the state name filled in."""
    clean = {k: str(addr.get(k) or "") for k in ADDRESS_KEYS}
    return {**clean, "state": STATES.get(clean["state_code"], "")}


def customer_price(price: dict) -> dict:
    p = {k: v for k, v in price.items() if k != "cost_total"}
    p["lines"] = [{k: v for k, v in line.items() if k != "cost"} for line in price.get("lines", [])]
    return p


def order_summary(o: Order) -> dict:
    analysis = o.upload.analysis if o.upload_id else None
    return {
        "reference": o.reference,
        "service": service_of(o.spec),
        "title": title(o.spec, analysis),
        "status": o.status,
        "status_label": S(o.status).label,
        "payment_status": o.payment_status,
        "total": o.total,
        "quantity": o.spec.get("quantity"),
        "layers": o.spec.get("layers"),
        "size": f"{o.spec.get('width_mm')} × {o.spec.get('height_mm')} mm",
        "lane": o.spec.get("lane"),
        "dispatch_estimate": o.dispatch_estimate,
        "created_at": o.created_at,
    }


def order_detail(o: Order) -> dict:
    site = SiteSettings.load()
    bank = None
    if o.payment_method == PaymentMethod.BANK_TRANSFER and o.payment_status == PaymentStatus.PENDING and site:
        bank = {"account_name": site.bank_account_name, "bank_name": site.bank_name,
                "account_number": site.bank_account_number, "ifsc": site.bank_ifsc, "upi_id": site.upi_id,
                "reference": o.reference, "is_placeholder": site.is_placeholder}
    return {
        **order_summary(o),
        "spec": o.spec,
        "summary": summary(o.spec, o.upload.analysis if o.upload_id else None),
        "price": customer_price(o.price),
        "payment_method": o.payment_method,
        "payment_method_label": PaymentMethod(o.payment_method).label,
        "bank_transfer": bank,
        "shipping_address": o.shipping_address,
        "billing_address": o.billing_address,
        "gstin": o.gstin,
        "customer_notes": o.customer_notes,
        "files": upload_json(o.upload),
        "file_revisions": o.file_revisions,
        "events": [
            {"from": e.from_status, "to": e.to_status, "to_label": S(e.to_status).label, "note": e.note,
             "by": e.actor_role, "at": e.created_at}
            for e in o.events.all()
        ],
        "comments": [
            {"body": c.body, "by": c.author_role, "at": c.created_at,
             "attachment": {"name": c.attachment_name, "url": get_storage().presigned_get(
                 c.attachment_key, c.attachment_name or "screenshot", expires=settings.DOWNLOAD_URL_SECONDS)}
             if c.attachment_key else None}
            for c in o.comments.filter(is_internal=False)
        ],
        "tracking": {"courier": o.courier, "number": o.tracking_number, "url": o.tracking_url}
        if o.tracking_number else None,
        "invoice": None,  # Phase 5
        "actions": {
            "cancel": o.status in CANCELLABLE,
            "reupload": o.status == S.DFM_ISSUES,
            "approve_as_is": can(o, S.APPROVED, "CUSTOMER"),
            "comment": o.status not in (S.CANCELLED, S.REFUNDED),
            "reorder": True,
        },
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def checkout_options(request):
    """Quote + saved addresses + payment methods for the checkout page."""
    q = _quote_for(request.user, request.query_params.get("quote_id"), request.query_params.get("key"))
    from apps.accounts.serializers import AddressSerializer
    from apps.quotes.views import quote_json

    return Response({
        "quote": {"id": str(q.pk), **quote_json(q)},
        "already_ordered": hasattr(q, "order") and Order.objects.filter(quote=q).exists(),
        "addresses": AddressSerializer(Address.objects.filter(user=request.user), many=True).data,
        "payment_methods": services.payment_methods_for(request.user),
        "profile": {"name": request.user.name, "phone": request.user.phone, "company": request.user.company,
                    "gstin": request.user.gstin},
    })


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def checkout_price(request):
    """Re-price for a delivery pincode before placing the order."""
    q = _quote_for(request.user, request.data.get("quote_id"), request.data.get("quote_key"))
    pincode = str(request.data.get("pincode", ""))
    if not (len(pincode) == 6 and pincode.isdigit() and pincode[0] != "0"):
        return Response({"error": "Enter a valid 6-digit pincode.", "fields": {"pincode": ["Enter a valid 6-digit pincode."]}}, status=400)
    try:
        result = services.price_for_checkout(q, pincode)
    except CheckoutError as exc:
        return _err(exc)
    return Response(customer_price(result.to_json(internal=True)))


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def orders(request):
    if request.method == "GET":
        return Response([order_summary(o) for o in Order.objects.filter(user=request.user)])

    ser = CheckoutSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    d = ser.validated_data
    q = _quote_for(request.user, d["quote_id"], d.get("quote_key"))
    shipping = _with_state(dict(d["shipping_address"]))
    billing = shipping if d["billing_same"] else _with_state(dict(d["billing_address"]))
    try:
        order, created = services.place_order(
            user=request.user, quote=q, shipping=shipping, billing=billing, gstin=d.get("gstin", ""),
            payment_method=d.get("payment_method") or PaymentMethod.BANK_TRANSFER, notes=d.get("notes", ""),
            idempotency_key=d.get("idempotency_key") or f"quote-{q.pk}", expected_total=d.get("expected_total"),
        )
    except CheckoutError as exc:
        return _err(exc)

    if created and d["save_address"]:
        user = request.user
        if not Address.objects.filter(user=user, line1=shipping["line1"], pincode=shipping["pincode"]).exists():
            Address.objects.create(user=user, is_default=not Address.objects.filter(user=user).exists(),
                                   **{k: shipping[k] for k in ADDRESS_KEYS})
        changed = []
        for field, value in (("name", shipping["name"]), ("phone", shipping["phone"]), ("gstin", d.get("gstin", ""))):
            if value and not getattr(user, field):
                setattr(user, field, value)
                changed.append(field)
        if changed:
            user.save(update_fields=changed)
    return Response(order_detail(order), status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def order_view(request, ref):
    return Response(order_detail(_order_for(request.user, ref)))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def cancel(request, ref):
    o = _order_for(request.user, ref)
    try:
        transition(o, S.CANCELLED, actor=request.user, role="CUSTOMER",
                   note=str(request.data.get("reason", ""))[:300] or "Cancelled by customer")
    except TransitionError as exc:
        return _err(exc)
    return Response(order_detail(o))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def approve_as_is(request, ref):
    o = _order_for(request.user, ref)
    try:
        transition(o, S.APPROVED, actor=request.user, role="CUSTOMER",
                   note="Customer approved the design as-is after DFM review")
    except TransitionError as exc:
        return _err(exc)
    return Response(order_detail(o))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def reupload(request, ref):
    o = _order_for(request.user, ref)
    ser = TokenUploadSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    try:
        up = Upload.objects.get(pk=ObjectId(ser.validated_data["upload_id"]))
    except (InvalidId, Upload.DoesNotExist):
        raise NotFound() from None
    if not up.check_token(ser.validated_data["upload_token"]):
        raise PermissionDenied()
    try:
        services.reupload(o, up, request.user)
    except (CheckoutError, TransitionError) as exc:
        return _err(exc)
    return Response(order_detail(o))


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def comment(request, ref):
    o = _order_for(request.user, ref)
    if o.status in (S.CANCELLED, S.REFUNDED):
        return Response({"error": "This order is closed. Please use the contact page."}, status=400)
    ser = CommentSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    DfmComment.objects.create(order=o, author=request.user, author_role="CUSTOMER", body=ser.validated_data["body"])
    return Response(order_detail(o), status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def reorder(request, ref):
    o = _order_for(request.user, ref)
    spec = {**o.spec}
    quote, key = services.new_quote_from(spec, o.upload, request.user)
    return Response({"quote_id": str(quote.pk), "key": key, "reference": quote.reference, "status": quote.status},
                    status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def refresh_quote(request, pk):
    """Re-price an expired quote with today's rates (creates a new quote)."""
    q = _quote_for(request.user, pk, request.data.get("key"))
    if not q.upload:
        raise NotFound()
    quote, key = services.new_quote_from(q.spec, q.upload, request.user)
    return Response({"quote_id": str(quote.pk), "key": key, "reference": quote.reference, "status": quote.status},
                    status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def my_quotes(request):
    qs = Quote.objects.filter(owner=request.user).exclude(status=Quote.Status.ORDERED)
    return Response([
        {"id": str(q.pk), "reference": q.reference, "status": q.status, "total": q.result.get("total"),
         "service": q.service, "title": title(q.spec, q.upload.analysis if q.upload_id else None),
         "spec": {k: q.spec.get(k) for k in ("layers", "width_mm", "height_mm", "quantity", "lane")},
         "created_at": q.created_at, "expires_at": q.expires_at, "expired": q.is_expired}
        for q in qs
    ])
