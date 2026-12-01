import logging

from django.conf import settings
from django.core.mail import send_mail
from rest_framework import status
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.response import Response

from drpcb.throttles import scoped

from .serializers import ContactSerializer

log = logging.getLogger(__name__)


@api_view(["POST"])
@throttle_classes([scoped("contact")])
def contact(request):
    ser = ContactSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    if ser.validated_data.get("website"):
        # Bot filled the honeypot: pretend success, store nothing.
        return Response({"ok": True}, status=status.HTTP_201_CREATED)

    msg = ser.save(ip_address=_client_ip(request))
    try:
        send_mail(
            subject=f"[Tamric PCBs] New contact message: {msg.get_topic_display()}",
            message=(
                f"From: {msg.name} <{msg.email}>\nPhone: {msg.phone or '-'}\n"
                f"Company: {msg.company or '-'}\nTopic: {msg.get_topic_display()}\n\n{msg.message}"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.ADMIN_NOTIFY_EMAIL],
        )
    except Exception:  # message is saved; email failure must not lose it
        log.exception("failed to email admin about contact message %s", msg.pk)
    return Response({"ok": True}, status=status.HTTP_201_CREATED)


def _client_ip(request) -> str | None:
    fwd = request.META.get("HTTP_X_FORWARDED_FOR")
    if fwd and settings.REST_FRAMEWORK.get("NUM_PROXIES"):
        return fwd.split(",")[-1].strip()
    return request.META.get("REMOTE_ADDR")
