from bson import ObjectId
from bson.errors import InvalidId
from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, throttle_classes
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response

from apps.contact.views import _client_ip
from drpcb.throttles import scoped

from . import services
from .models import Quote, RateCard, Upload, hash_token, new_token
from .ratecard import FINISHES, LANES, MASK_COLOURS, SILK_COLOURS, THICKNESSES
from .serializers import PriceRequestSerializer, SaveQuoteSerializer, TokenSerializer, UploadCreateSerializer, spec_from
from .storage import get_storage


def _get(model, pk):
    try:
        return model.objects.get(pk=ObjectId(str(pk)))
    except (InvalidId, TypeError, model.DoesNotExist):
        raise NotFound() from None


def _upload_for(upload_id, token) -> Upload | None:
    if not upload_id:
        return None
    upload = _get(Upload, upload_id)
    if not upload.check_token(token):
        raise PermissionDenied()
    return upload


def upload_json(u: Upload) -> dict:
    return {
        "id": str(u.pk),
        "status": u.status,
        "filename": u.original_name,
        "size": u.size,
        "error": u.error or None,
        "analysis": u.analysis,
    }


@api_view(["GET"])
def options(request):
    """Everything the quote form needs: choices, defaults and rate-card flags."""
    card = RateCard.active()
    rates = card.parsed
    return Response({
        "layers": [1, 2, 4, 6],
        "quantities": [5, 10, 15, 20, 30, 50, 100],
        "thicknesses": list(THICKNESSES),
        "copper_oz": [1, 2],
        "finishes": [{"value": "HASL_LF", "label": "HASL lead-free"}, {"value": "ENIG", "label": "ENIG"}][: len(FINISHES)],
        "mask_colours": list(MASK_COLOURS),
        "silk_colours": list(SILK_COLOURS),
        "lanes": [{"value": k, "label": rates.lanes[k].label} for k in LANES],
        "max_upload_mb": settings.UPLOAD_MAX_BYTES // (1024 * 1024),
        "quote_valid_days": settings.QUOTE_VALID_DAYS,
        "rate_card_version": card.version,
        "rate_card_placeholder": card.is_placeholder,
        "limits": {"min_drill_mm": rates.limits.min_drill_mm, "min_trace_mm": rates.limits.min_trace_mm},
    })


@api_view(["POST"])
@throttle_classes([scoped("upload")])
def create_upload(request):
    ser = UploadCreateSerializer(data=request.data, context={"max_bytes": settings.UPLOAD_MAX_BYTES})
    ser.is_valid(raise_exception=True)
    token = new_token()
    key = f"uploads/{timezone.now():%Y/%m}/{new_token()[:16]}.zip"
    upload = Upload.objects.create(
        original_name=ser.validated_data["filename"],
        declared_size=ser.validated_data["size"],
        storage_key=key,
        token_hash=hash_token(token),
        owner=request.user if request.user.is_authenticated else None,
        ip_address=_client_ip(request),
    )
    post = get_storage().presigned_post(key, settings.UPLOAD_MAX_BYTES, "application/zip")
    return Response(
        {"id": str(upload.pk), "token": token, "upload": {"url": post.url, "fields": post.fields}},
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@throttle_classes([scoped("upload")])
def complete_upload(request, pk):
    ser = TokenSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    upload = _upload_for(pk, ser.validated_data["token"])
    upload = services.process_upload(upload)
    code = status.HTTP_200_OK if upload.status == Upload.Status.READY else status.HTTP_422_UNPROCESSABLE_ENTITY
    body = upload_json(upload)
    if code != 200:
        body = {"error": upload.error, **body}
    return Response(body, status=code)


@api_view(["GET"])
def upload_download(request, pk):
    upload = _upload_for(pk, request.query_params.get("token"))
    if upload.status != Upload.Status.READY:
        raise NotFound()
    url = get_storage().presigned_get(upload.storage_key, upload.original_name, expires=settings.DOWNLOAD_URL_SECONDS)
    return Response({"url": url, "expires_in": settings.DOWNLOAD_URL_SECONDS})


@api_view(["POST"])
@throttle_classes([scoped("quote")])
def price(request):
    ser = PriceRequestSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    upload = _upload_for(ser.validated_data.get("upload_id"), ser.validated_data.get("upload_token"))
    if upload and upload.status != Upload.Status.READY:
        raise ValidationError({"upload_id": ["That upload hasn't been analysed successfully."]})
    result, card = services.compute(spec_from(ser.validated_data["spec"]), upload)
    return Response({"rate_card_version": card.version, **result.to_json()})


@api_view(["POST"])
@throttle_classes([scoped("quote")])
def save_quote(request):
    ser = SaveQuoteSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    upload = _upload_for(ser.validated_data["upload_id"], ser.validated_data["upload_token"])
    if upload.status != Upload.Status.READY:
        raise ValidationError({"upload_id": ["Upload your Gerbers successfully before saving a quote."]})
    spec = spec_from(ser.validated_data["spec"])
    # Never trust prices from the browser: recompute on the server.
    result, card = services.compute(spec, upload)
    key = new_token()
    quote = Quote.objects.create(
        reference=Quote.make_reference(),
        upload=upload,
        spec={**ser.validated_data["spec"], "pincode": spec.pincode},
        result=result.to_json(internal=True),
        rate_card=card,
        status=Quote.Status.PRICED if result.status == "priced" else Quote.Status.MANUAL,
        email=ser.validated_data.get("email", ""),
        notes=ser.validated_data.get("notes", ""),
        owner=request.user if request.user.is_authenticated else None,
        key_hash=hash_token(key),
    )
    return Response(
        {"id": str(quote.pk), "key": key, "reference": quote.reference, **quote_json(quote)},
        status=status.HTTP_201_CREATED,
    )


def quote_json(q: Quote) -> dict:
    result = dict(q.result)
    result.pop("cost_total", None)
    result["lines"] = [{k: v for k, v in line.items() if k != "cost"} for line in result.get("lines", [])]
    return {
        "reference": q.reference,
        "status": q.status,
        "spec": q.spec,
        "result": result,
        "rate_card_version": q.rate_card.version,
        "created_at": q.created_at,
        "expires_at": q.expires_at,
        "expired": q.is_expired,
        "upload": upload_json(q.upload) if q.upload else None,
        "notes": q.notes,
    }


@api_view(["GET"])
def get_quote(request, pk):
    q = _get(Quote, pk)
    is_owner = request.user.is_authenticated and q.owner_id == request.user.pk
    if not (is_owner or q.check_key(request.query_params.get("key"))):
        raise NotFound()  # don't reveal that the quote exists
    return Response(quote_json(q))


@api_view(["GET"])
def quote_download(request, pk):
    """Signed URL for a saved quote's Gerber ZIP (for the preview), authorised by the quote key."""
    q = _get(Quote, pk)
    is_owner = request.user.is_authenticated and q.owner_id == request.user.pk
    if not (is_owner or q.check_key(request.query_params.get("key"))) or not q.upload:
        raise NotFound()
    url = get_storage().presigned_get(q.upload.storage_key, q.upload.original_name, expires=settings.DOWNLOAD_URL_SECONDS)
    return Response({"url": url, "expires_in": settings.DOWNLOAD_URL_SECONDS})
