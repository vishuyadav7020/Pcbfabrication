"""Checkout and customer order actions."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from django.conf import settings
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.quotes.models import Quote, RateCard, Upload, hash_token, new_token
from apps.quotes.pricing import Spec, price_manual, price_quote
from apps.quotes.print3d import model_from, price_print, price_print_manual, spec_from_dict
from apps.quotes.services import detected_from, holidays
from apps.quotes.services_catalog import dispatch_key
from drpcb.counters import next_value

from .models import Order, OrderEvent, PaymentMethod
from .models import OrderStatus as S
from .workflow import transition


class CheckoutError(ValueError):
    """Message is safe to show to the customer. `code` lets the UI react."""

    def __init__(self, message: str, code: str = "invalid", **extra):
        super().__init__(message)
        self.code = code
        self.extra = extra


def spec_of(quote: Quote, pincode: str | None) -> Spec:
    data = {k: v for k, v in quote.spec.items() if k in Spec.__dataclass_fields__}
    return replace(Spec(**data), pincode=pincode)


def price_for_checkout(quote: Quote, pincode: str):
    """Server-side price with the quote's locked rate card and the delivery pincode."""
    if quote.status not in (Quote.Status.PRICED, Quote.Status.MANUAL_PRICED):
        raise CheckoutError("This quote needs a manual price before it can be ordered.", "manual")
    if quote.is_expired:
        raise CheckoutError("This quote has expired. Re-price it with today's rates to continue.", "expired")
    if not quote.upload or quote.upload.status != Upload.Status.READY:
        raise CheckoutError("This quote has no valid design files attached.", "no_files")
    now = timezone.now()
    if quote.service == Quote.Service.PRINT3D:
        spec = spec_from_dict({**quote.spec, "pincode": pincode})
        model = model_from(quote.upload.analysis)
        if quote.status == Quote.Status.MANUAL_PRICED:
            m = quote.result["manual"]
            return price_print_manual(spec, model, quote.rate_card.data, m["goods_amount"], m["label"],
                                      m["dispatch_days"], m.get("cost_estimate", 0), holidays(), now)
        result = price_print(spec, model, quote.rate_card.data, holidays(), now)
    elif quote.status == Quote.Status.MANUAL_PRICED:
        m = quote.result["manual"]
        return price_manual(spec_of(quote, pincode), quote.rate_card.parsed, m["goods_amount"], m["label"],
                            m["dispatch_days"], m.get("cost_estimate", 0), holidays(), now)
    else:
        result = price_quote(spec_of(quote, pincode), quote.rate_card.parsed, detected_from(quote.upload),
                             holidays(), now)
    if result.status != "priced":
        raise CheckoutError("This quote can't be priced automatically any more. Please contact us.", "manual")
    return result


def payment_methods_for(user) -> list[dict]:
    pay_later = user.pay_later_approved or settings.PAY_LATER_FOR_ALL
    return [
        {"value": PaymentMethod.RAZORPAY, "label": PaymentMethod.RAZORPAY.label, "available": False,
         "note": "Coming soon"},
        {"value": PaymentMethod.BANK_TRANSFER, "label": PaymentMethod.BANK_TRANSFER.label, "available": pay_later,
         "note": "" if pay_later else "Available to approved business customers"},
    ]


def make_reference(today: date | None = None) -> str:
    year = (today or timezone.localdate()).year
    return f"LX{year % 100:02d}-{next_value(f'order-{year}'):05d}"


def place_order(*, user, quote: Quote, shipping: dict, billing: dict, gstin: str, payment_method: str,
                notes: str, idempotency_key: str, expected_total: int | None) -> tuple[Order, bool]:
    """Create the order. Returns (order, created). Safe to retry with the same idempotency key."""
    idem = f"{user.pk}:{idempotency_key}"
    existing = Order.objects.filter(idempotency_key=idem).first()
    if existing:
        return existing, False
    if Order.objects.filter(quote=quote).exists():
        raise CheckoutError("This quote has already been ordered. Use “Reorder” from your dashboard to order again.",
                            "already_ordered")

    allowed = {m["value"] for m in payment_methods_for(user) if m["available"]}
    if payment_method not in allowed:
        raise CheckoutError("That payment method isn't available for your account.", "payment_method")

    result = price_for_checkout(quote, shipping["pincode"])
    if expected_total is not None and expected_total != result.total:
        raise CheckoutError("The price changed (usually shipping for the new pincode). Please review the new total.",
                            "price_changed", total=result.total)

    try:
        with transaction.atomic():
            order = Order.objects.create(
                reference=make_reference(),
                user=user,
                quote=quote,
                upload=quote.upload,
                file_revisions=[{"upload_id": str(quote.upload.pk), "filename": quote.upload.original_name,
                                 "at": timezone.now().isoformat(), "note": "Original files"}],
                rate_card=quote.rate_card,
                spec={**quote.spec, "pincode": shipping["pincode"]},
                price=result.to_json(internal=True),
                total=result.total,
                payment_method=payment_method,
                shipping_address=shipping,
                billing_address=billing,
                gstin=gstin,
                customer_notes=notes,
                dispatch_estimate=date.fromisoformat(result.dispatch[dispatch_key(quote.spec)]),
                idempotency_key=idem,
            )
            OrderEvent.objects.create(order=order, to_status=S.PENDING_DFM, actor=user, actor_role="CUSTOMER",
                                      note="Order placed")
            Upload.objects.filter(pk=quote.upload.pk).update(is_locked=True, owner=user)
            Quote.objects.filter(pk=quote.pk).update(status=Quote.Status.ORDERED, owner=user)
    except IntegrityError:
        # A concurrent duplicate submit won the race; return that order.
        existing = Order.objects.filter(idempotency_key=idem).first()
        if existing:
            return existing, False
        raise CheckoutError("This quote has already been ordered.", "already_ordered") from None
    return order, True


def reupload(order: Order, upload: Upload, user) -> Order:
    if order.status != S.DFM_ISSUES:
        raise CheckoutError("You can only upload new files while the order is waiting for fixes.", "status")
    if upload.status != Upload.Status.READY:
        raise CheckoutError("The new files couldn't be read. Please upload a valid file.", "no_files")
    if upload.kind != order.upload.kind:
        kind = "3D model (STL or OBJ)" if order.upload.kind == Upload.Kind.MODEL else "Gerber ZIP"
        raise CheckoutError(f"Please upload a {kind} for this order.", "no_files")
    old, new = order.upload.analysis or {}, upload.analysis or {}
    changes = []
    if upload.kind == Upload.Kind.MODEL:
        if (old.get("x_mm"), old.get("y_mm"), old.get("z_mm")) != (new.get("x_mm"), new.get("y_mm"), new.get("z_mm")):
            changes.append(f"size {old.get('x_mm')}×{old.get('y_mm')}×{old.get('z_mm')} → {new.get('x_mm')}×{new.get('y_mm')}×{new.get('z_mm')} mm")
        if old.get("volume_cm3") != new.get("volume_cm3"):
            changes.append(f"volume {old.get('volume_cm3')} → {new.get('volume_cm3')} cm³")
    elif old.get("copper_layers") != new.get("copper_layers"):
        changes.append(f"layers {old.get('copper_layers')} → {new.get('copper_layers')}")
    if (old.get("width_mm"), old.get("height_mm")) != (new.get("width_mm"), new.get("height_mm")):
        changes.append(f"size {old.get('width_mm')}×{old.get('height_mm')} → {new.get('width_mm')}×{new.get('height_mm')} mm")
    note = f"Customer uploaded fixed files ({upload.original_name})"
    if changes:
        note += "; " + ", ".join(changes) + ". Any price change will be confirmed before fabrication."
    with transaction.atomic():
        Upload.objects.filter(pk=upload.pk).update(is_locked=True, owner=user)
        order.upload = upload
        order.file_revisions = [*order.file_revisions, {
            "upload_id": str(upload.pk), "filename": upload.original_name, "at": timezone.now().isoformat(),
            "note": "Fixed files after DFM review"}]
        order.save(update_fields=["upload", "file_revisions", "updated_at"])
        transition(order, S.PENDING_DFM, actor=user, role="CUSTOMER", note=note)
    return order


def new_quote_from(source_spec: dict, upload: Upload, user) -> tuple[Quote, str]:
    """A fresh quote (current rate card) for the same files and specs: used by reorder and re-price."""
    card = RateCard.active()
    if upload.kind == Upload.Kind.MODEL:
        service = Quote.Service.PRINT3D
        spec = spec_from_dict(source_spec)
        data = {k: v for k, v in source_spec.items() if k in spec.__dataclass_fields__}
        result = price_print(spec, model_from(upload.analysis), card.data, holidays(), timezone.now())
    else:
        service = Quote.Service.PCB
        data = {k: v for k, v in source_spec.items() if k in Spec.__dataclass_fields__}
        result = price_quote(Spec(**data), card.parsed, detected_from(upload), holidays(), timezone.now())
    key = new_token()
    quote = Quote.objects.create(
        reference=Quote.make_reference(),
        service=service,
        upload=upload,
        spec=data,
        result=result.to_json(internal=True),
        rate_card=card,
        status=Quote.Status.PRICED if result.status == "priced" else Quote.Status.MANUAL,
        email=user.email,
        owner=user,
        key_hash=hash_token(key),
    )
    return quote, key
