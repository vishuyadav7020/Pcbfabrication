"""Glue between the models, storage, analysis and the pure pricing engine."""

from __future__ import annotations

import hashlib
import logging
from datetime import datetime

from django.conf import settings
from django.utils import timezone

from apps.catalog.models import Holiday

from .analysis import AnalysisError, analyse_zip
from .models import RateCard, Upload
from .pricing import Detected, QuoteResult, Spec, price_quote
from .storage import StorageError, get_storage

log = logging.getLogger(__name__)


def holidays() -> frozenset:
    return frozenset(Holiday.objects.values_list("date", flat=True))


def detected_from(upload: Upload | None) -> Detected | None:
    if not upload or upload.status != Upload.Status.READY or not upload.analysis:
        return None
    a = upload.analysis
    return Detected(
        copper_layers=a.get("copper_layers") or None,
        width_mm=a.get("width_mm") or None,
        height_mm=a.get("height_mm") or None,
        min_drill_mm=a.get("min_drill_mm"),
        min_trace_mm=a.get("min_trace_mm"),
    )


def compute(spec: Spec, upload: Upload | None, card: RateCard | None = None, now: datetime | None = None) -> tuple[QuoteResult, RateCard]:
    card = card or RateCard.active()
    result = price_quote(spec, card.parsed, detected_from(upload), holidays(), now or timezone.now())
    if upload is None:
        result.warnings.append("Estimate only: upload your Gerbers to check drills and traces and save the quote.")
    return result, card


def process_upload(upload: Upload) -> Upload:
    """Fetch the uploaded object, validate and analyse it. Idempotent."""
    if upload.status == Upload.Status.READY:
        return upload
    storage = get_storage()
    max_bytes = settings.UPLOAD_MAX_BYTES
    size = storage.size(upload.storage_key)
    if size is None:
        upload.status, upload.error = Upload.Status.FAILED, "We didn't receive the file. Please upload it again."
    elif size > max_bytes:
        upload.status, upload.error = Upload.Status.FAILED, "The file is larger than 25 MB."
    else:
        try:
            data = storage.read(upload.storage_key, max_bytes)
            upload.size = len(data)
            upload.sha256 = hashlib.sha256(data).hexdigest()
            upload.analysis = analyse_zip(data)
            upload.status, upload.error = Upload.Status.READY, ""
        except AnalysisError as exc:
            upload.status, upload.error = Upload.Status.FAILED, str(exc)
        except StorageError:
            upload.status, upload.error = Upload.Status.FAILED, "The file is larger than 25 MB."
        except Exception:  # unexpected parser crash: don't leak internals
            log.exception("analysis failed for upload %s", upload.pk)
            upload.status = Upload.Status.FAILED
            upload.error = "We couldn't read these files. Please check the export, or email them to us and we'll quote manually."
    upload.analysed_at = timezone.now()
    upload.save()
    if upload.status == Upload.Status.FAILED:
        storage.delete(upload.storage_key)  # don't keep rejected files
    return upload
