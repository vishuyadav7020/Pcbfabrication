"""Staff order management: list, detail, status, DFM comments, fab, shipping, payment, rating, CSV."""

import csv
import re
from datetime import date, datetime, time, timedelta

from bson import ObjectId
from bson.errors import InvalidId
from django.conf import settings
from django.db.models import Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from apps.orders.models import DfmComment, Order, PaymentStatus
from apps.orders.models import OrderStatus as S
from apps.orders.views import order_detail, order_summary
from apps.orders.workflow import ALLOWED, TransitionError, requirements, transition
from apps.quotes.models import Upload
from apps.quotes.storage import get_storage
from apps.quotes.services_catalog import service_of, title
from apps.quotes.views import upload_json

from .models import Courier, FabRating, PartnerFab
from .permissions import IsStaffAdmin

ATTACH_TYPES = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}
ATTACH_MAX = 5 * 1024 * 1024
OPEN_STATUSES = {S.PENDING_DFM, S.DFM_ISSUES, S.APPROVED, S.IN_FABRICATION, S.QC_INSPECTION}


def day_start(d: date) -> datetime:
    return timezone.make_aware(datetime.combine(d, time.min))


def get_order(ref) -> Order:
    try:
        return Order.objects.select_related("user", "upload", "partner_fab", "courier_ref").get(reference=ref)
    except Order.DoesNotExist:
        raise NotFound() from None


def is_overdue(o: Order, today: date | None = None) -> bool:
    today = today or timezone.localdate()
    return bool(o.dispatch_estimate and o.dispatch_estimate < today and o.status in OPEN_STATUSES)


def margin(o: Order) -> dict:
    """Customer price (excl. GST) vs fab cost vs shipping cost. Estimates until actuals are entered."""
    p = o.price
    revenue = p.get("taxable_value", 0)
    fab_actual = o.fab_cost is not None
    ship_actual = o.shipping_cost is not None
    fab = o.fab_cost if fab_actual else p.get("cost_total", 0)
    ship = o.shipping_cost if ship_actual else (p.get("shipping") or 0)
    gross = revenue - fab - ship
    return {
        "revenue_ex_gst": revenue,
        "gst": p.get("gst", 0),
        "fab_cost": fab,
        "fab_cost_is_actual": fab_actual,
        "shipping_cost": ship,
        "shipping_cost_is_actual": ship_actual,
        "gross_margin": gross,
        "margin_pct": round(gross / revenue * 100, 1) if revenue else 0,
    }


def attachment_url(key: str, name: str) -> str | None:
    if not key:
        return None
    return get_storage().presigned_get(key, name or "attachment", expires=settings.DOWNLOAD_URL_SECONDS)


def admin_detail(o: Order) -> dict:
    d = order_detail(o)
    d["comments"] = [
        {"id": str(c.pk), "body": c.body, "by": c.author_role, "author": c.author.email if c.author else None,
         "is_internal": c.is_internal, "at": c.created_at,
         "attachment": {"name": c.attachment_name, "url": attachment_url(c.attachment_key, c.attachment_name)}
         if c.attachment_key else None}
        for c in o.comments.select_related("author").all()
    ]
    d["events"] = [
        {"from": e.from_status, "to": e.to_status, "to_label": S(e.to_status).label, "note": e.note,
         "by": e.actor_role, "actor": e.actor.email if e.actor else None, "at": e.created_at}
        for e in o.events.select_related("actor").all()
    ]
    d["customer"] = {"id": str(o.user.pk), "email": o.user.email, "name": o.user.name, "phone": o.user.phone,
                     "company": o.user.company, "pay_later_approved": o.user.pay_later_approved,
                     "orders": Order.objects.filter(user=o.user).count()}
    d["revisions"] = [
        {**r, "analysis": (Upload.objects.filter(pk=ObjectId(r["upload_id"])).values_list("analysis", flat=True).first())}
        for r in o.file_revisions
    ]
    d["files"] = upload_json(o.upload)
    d["fab"] = {"partner_fab_id": str(o.partner_fab_id) if o.partner_fab_id else None,
                "partner_fab": o.partner_fab.name if o.partner_fab else None,
                "fab_order_number": o.fab_order_number, "fab_cost": o.fab_cost,
                "fab_expected_date": o.fab_expected_date}
    d["shipping"] = {"courier_id": str(o.courier_ref_id) if o.courier_ref_id else None, "courier": o.courier,
                     "tracking_number": o.tracking_number, "tracking_url": o.tracking_url,
                     "shipping_cost": o.shipping_cost, "shipped_at": o.shipped_at}
    d["payment"] = {"status": o.payment_status, "method": o.payment_method, "paid_at": o.paid_at,
                    "reference": o.payment_reference}
    rating = FabRating.objects.filter(order=o).first()
    d["rating"] = {"score": rating.score, "notes": rating.notes} if rating else None
    d["margin"] = margin(o)
    d["overdue"] = is_overdue(o)
    d["next_statuses"] = [
        {"value": to, "label": S(to).label, "blocked_by": requirements(o, to)} for to in sorted(ALLOWED[o.status])
    ]
    d["internal_cost_basis"] = o.price.get("cost_total")
    return d


@api_view(["GET"])
@permission_classes([IsStaffAdmin])
def order_list(request):
    qs = Order.objects.select_related("user", "partner_fab").all()
    st = request.query_params.get("status")
    if st == "OVERDUE":
        qs = qs.filter(status__in=OPEN_STATUSES, dispatch_estimate__lt=timezone.localdate())
    elif st == "UNPAID":
        qs = qs.filter(payment_status=PaymentStatus.PENDING).exclude(status__in=[S.CANCELLED, S.REFUNDED])
    elif st:
        qs = qs.filter(status=st)
    if q := request.query_params.get("q", "").strip():
        qs = qs.filter(Q(reference__icontains=q) | Q(user__email__icontains=q) | Q(fab_order_number__icontains=q))
    limit = min(int(request.query_params.get("limit", 50)), 200)
    offset = int(request.query_params.get("offset", 0))
    total = qs.count()
    rows = []
    for o in qs[offset: offset + limit]:
        m = margin(o)
        rows.append({**order_summary(o), "customer": o.user.email, "partner_fab": o.partner_fab.name if o.partner_fab else None,
                     "overdue": is_overdue(o), "gross_margin": m["gross_margin"], "margin_pct": m["margin_pct"],
                     "margin_is_estimate": not (m["fab_cost_is_actual"] and m["shipping_cost_is_actual"])})
    return Response({"count": total, "results": rows})


@api_view(["GET"])
@permission_classes([IsStaffAdmin])
def order_view(request, ref):
    return Response(admin_detail(get_order(ref)))


class StatusInput(serializers.Serializer):
    to = serializers.ChoiceField(choices=S.choices)
    note = serializers.CharField(required=False, allow_blank=True, max_length=500)


@api_view(["POST"])
@permission_classes([IsStaffAdmin])
def order_status(request, ref):
    o = get_order(ref)
    ser = StatusInput(data=request.data)
    ser.is_valid(raise_exception=True)
    try:
        transition(o, ser.validated_data["to"], actor=request.user, role="ADMIN", note=ser.validated_data.get("note", ""))
    except TransitionError as exc:
        return Response({"error": str(exc)}, status=400)
    if ser.validated_data["to"] == S.SHIPPED and not o.shipped_at:
        o.shipped_at = timezone.now()
        o.save(update_fields=["shipped_at"])
    if ser.validated_data["to"] == S.REFUNDED:
        o.payment_status = PaymentStatus.REFUNDED if o.payment_status == PaymentStatus.PAID else o.payment_status
        o.save(update_fields=["payment_status"])
    return Response(admin_detail(o))


class AttachmentInput(serializers.Serializer):
    filename = serializers.CharField(max_length=200)
    content_type = serializers.ChoiceField(choices=list(ATTACH_TYPES))
    size = serializers.IntegerField(min_value=1, max_value=ATTACH_MAX,
                                    error_messages={"max_value": "Screenshots must be 5 MB or smaller."})


@api_view(["POST"])
@permission_classes([IsStaffAdmin])
def attachment_upload(request, ref):
    o = get_order(ref)
    ser = AttachmentInput(data=request.data)
    ser.is_valid(raise_exception=True)
    ext = ATTACH_TYPES[ser.validated_data["content_type"]]
    key = f"dfm/{o.reference}/{ObjectId()}{ext}"
    post = get_storage().presigned_post(key, ATTACH_MAX, ser.validated_data["content_type"])
    return Response({"key": key, "upload": {"url": post.url, "fields": post.fields}}, status=201)


class CommentInput(serializers.Serializer):
    body = serializers.CharField(max_length=5000, min_length=2)
    is_internal = serializers.BooleanField(default=False)
    attachment_key = serializers.CharField(required=False, allow_blank=True, max_length=300)
    attachment_name = serializers.CharField(required=False, allow_blank=True, max_length=200)


@api_view(["POST"])
@permission_classes([IsStaffAdmin])
def order_comment(request, ref):
    o = get_order(ref)
    ser = CommentInput(data=request.data)
    ser.is_valid(raise_exception=True)
    key = ser.validated_data.get("attachment_key", "")
    if key and (not key.startswith(f"dfm/{o.reference}/") or get_storage().size(key) is None):
        raise ValidationError({"attachment_key": ["Upload the screenshot first."]})
    DfmComment.objects.create(order=o, author=request.user, author_role="ADMIN", body=ser.validated_data["body"],
                              is_internal=ser.validated_data["is_internal"], attachment_key=key,
                              attachment_name=ser.validated_data.get("attachment_name", "")[:200])
    return Response(admin_detail(o), status=201)


def _oid_or_none(v, model, label):
    if v in (None, ""):
        return None
    try:
        return model.objects.get(pk=ObjectId(str(v)))
    except (InvalidId, model.DoesNotExist):
        raise ValidationError({label: ["Not found."]}) from None


class FabInput(serializers.Serializer):
    partner_fab_id = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    fab_order_number = serializers.CharField(required=False, allow_blank=True, max_length=80)
    fab_cost = serializers.IntegerField(required=False, allow_null=True, min_value=0)
    fab_expected_date = serializers.DateField(required=False, allow_null=True)


@api_view(["PATCH"])
@permission_classes([IsStaffAdmin])
def order_fab(request, ref):
    o = get_order(ref)
    ser = FabInput(data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    d = ser.validated_data
    if "partner_fab_id" in d:
        o.partner_fab = _oid_or_none(d["partner_fab_id"], PartnerFab, "partner_fab_id")
    for f in ("fab_order_number", "fab_cost", "fab_expected_date"):
        if f in d:
            setattr(o, f, d[f])
    o.save()
    return Response(admin_detail(o))


class ShippingInput(serializers.Serializer):
    courier_id = serializers.CharField(required=False, allow_blank=True, allow_null=True)
    tracking_number = serializers.RegexField(r"^[A-Za-z0-9 -]{0,80}$", required=False, allow_blank=True,
                                             error_messages={"invalid": "Use letters, numbers, spaces and dashes only."})
    shipping_cost = serializers.IntegerField(required=False, allow_null=True, min_value=0)


@api_view(["PATCH"])
@permission_classes([IsStaffAdmin])
def order_shipping(request, ref):
    o = get_order(ref)
    ser = ShippingInput(data=request.data, partial=True)
    ser.is_valid(raise_exception=True)
    d = ser.validated_data
    if "courier_id" in d:
        c = _oid_or_none(d["courier_id"], Courier, "courier_id")
        if c and not c.is_active and c.pk != o.courier_ref_id:
            raise ValidationError({"courier_id": ["That courier has been removed."]})
        o.courier_ref = c
        o.courier = c.name if c else ""
    if "tracking_number" in d:
        o.tracking_number = d["tracking_number"].strip()
    if "shipping_cost" in d:
        o.shipping_cost = d["shipping_cost"]
    o.tracking_url = o.courier_ref.tracking_url(o.tracking_number) if o.courier_ref else ""
    o.save()
    return Response(admin_detail(o))


class PaymentInput(serializers.Serializer):
    paid = serializers.BooleanField()
    reference = serializers.CharField(required=False, allow_blank=True, max_length=120)


@api_view(["POST"])
@permission_classes([IsStaffAdmin])
def order_payment(request, ref):
    from apps.orders.models import OrderEvent

    o = get_order(ref)
    ser = PaymentInput(data=request.data)
    ser.is_valid(raise_exception=True)
    paid = ser.validated_data["paid"]
    o.payment_status = PaymentStatus.PAID if paid else PaymentStatus.PENDING
    o.paid_at = timezone.now() if paid else None
    o.payment_reference = ser.validated_data.get("reference", "") if paid else ""
    o.save(update_fields=["payment_status", "paid_at", "payment_reference", "updated_at"])
    note = f"Payment {'received' if paid else 'marked as not received'}"
    if paid and o.payment_reference:
        note += f" (ref {o.payment_reference})"
    OrderEvent.objects.create(order=o, from_status=o.status, to_status=o.status, note=note, actor=request.user,
                              actor_role="ADMIN")
    return Response(admin_detail(o))


class RatingInput(serializers.Serializer):
    score = serializers.IntegerField(min_value=1, max_value=5)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=2000)


@api_view(["POST"])
@permission_classes([IsStaffAdmin])
def order_rating(request, ref):
    o = get_order(ref)
    if not o.partner_fab_id:
        return Response({"error": "Assign a partner fab before rating the batch."}, status=400)
    if o.status not in (S.QC_INSPECTION, S.SHIPPED, S.DELIVERED, S.REFUNDED):
        return Response({"error": "Rate the batch once it has arrived for inspection."}, status=400)
    ser = RatingInput(data=request.data)
    ser.is_valid(raise_exception=True)
    FabRating.objects.update_or_create(order=o, defaults={"fab": o.partner_fab, "rated_by": request.user,
                                                          **ser.validated_data})
    return Response(admin_detail(o))


@api_view(["GET"])
@permission_classes([IsStaffAdmin])
def order_file(request, ref, upload_id):
    o = get_order(ref)
    if upload_id not in {r["upload_id"] for r in o.file_revisions}:
        raise NotFound()
    up = Upload.objects.get(pk=ObjectId(upload_id))
    return Response({"url": get_storage().presigned_get(up.storage_key, up.original_name,
                                                        expires=settings.DOWNLOAD_URL_SECONDS)})


CSV_COLUMNS = [
    "reference", "created_at", "status", "payment_status", "customer_email", "customer_name", "gstin",
    "billing_state", "service", "description", "quantity", "goods_ex_gst", "shipping_charged",
    "taxable_value", "gst", "total", "partner_fab", "fab_order_number", "fab_cost", "shipping_cost",
    "gross_margin", "courier", "tracking_number", "dispatch_estimate",
]


def _rupees(paise):
    return "" if paise is None else f"{paise / 100:.2f}"


def _csv_safe(v) -> str:
    """Neutralise spreadsheet formula injection (=, +, -, @ at the start of a cell)."""
    s = "" if v is None else str(v)
    return "'" + s if re.match(r"^[=+\-@\t\r]", s) else s


@api_view(["GET"])
@permission_classes([IsStaffAdmin])
def orders_csv(request):
    qs = Order.objects.select_related("user", "partner_fab", "upload").all()
    if st := request.query_params.get("status"):
        qs = qs.filter(status=st)
    try:
        if frm := request.query_params.get("from"):
            qs = qs.filter(created_at__gte=day_start(date.fromisoformat(frm)))
        if to := request.query_params.get("to"):
            qs = qs.filter(created_at__lt=day_start(date.fromisoformat(to) + timedelta(days=1)))
    except ValueError:
        raise ValidationError({"from": ["Use dates like 2026-12-31."]}) from None
    resp = HttpResponse(content_type="text/csv; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="laminixpcb-orders-{timezone.localdate()}.csv"'
    resp.write("﻿")  # Excel-friendly UTF-8 BOM
    w = csv.writer(resp)
    w.writerow(CSV_COLUMNS)
    for o in qs:
        p, m = o.price, margin(o)
        w.writerow([_csv_safe(v) for v in [
            o.reference, timezone.localtime(o.created_at).strftime("%Y-%m-%d %H:%M"), o.status, o.payment_status,
            o.user.email, o.user.name, o.gstin, o.billing_address.get("state", ""), service_of(o.spec),
            title(o.spec, o.upload.analysis if o.upload_id else None), o.spec.get("quantity"),
            _rupees(p.get("goods_total")), _rupees(p.get("shipping")), _rupees(p.get("taxable_value")),
            _rupees(p.get("gst")), _rupees(o.total), o.partner_fab.name if o.partner_fab else "",
            o.fab_order_number, _rupees(o.fab_cost), _rupees(o.shipping_cost), _rupees(m["gross_margin"]),
            o.courier, o.tracking_number, o.dispatch_estimate or "",
        ]])
    return resp


@api_view(["GET"])
@permission_classes([IsStaffAdmin])
def dashboard(request):
    today = timezone.localdate()
    month_start = today.replace(day=1)
    live = Order.objects.exclude(status__in=[S.CANCELLED, S.REFUNDED])
    by_status = {s.value: Order.objects.filter(status=s.value).count() for s in S}
    month = list(live.filter(created_at__gte=day_start(month_start)))
    paid_month = [o for o in month if o.payment_status == PaymentStatus.PAID]
    open_orders = list(Order.objects.filter(status__in=OPEN_STATUSES).select_related("user"))
    overdue = [o for o in open_orders if is_overdue(o, today)]
    recent = Order.objects.select_related("user").order_by("-created_at")[:8]
    from apps.contact.models import ContactMessage
    from apps.quotes.models import Quote, RateCard

    card = RateCard.objects.filter(is_active=True).first()
    return Response({
        "new_today": Order.objects.filter(created_at__gte=day_start(today)).count(),
        "awaiting_dfm": by_status[S.PENDING_DFM],
        "waiting_on_customer": by_status[S.DFM_ISSUES],
        "unpaid": live.filter(payment_status=PaymentStatus.PENDING).count(),
        "by_status": [{"status": k, "label": S(k).label, "count": v} for k, v in by_status.items()],
        "revenue_month_ex_gst": sum(o.price.get("taxable_value", 0) for o in month),
        "revenue_month_paid_ex_gst": sum(o.price.get("taxable_value", 0) for o in paid_month),
        "orders_month": len(month),
        "overdue": [{**order_summary(o), "customer": o.user.email} for o in overdue],
        "recent": [{**order_summary(o), "customer": o.user.email} for o in recent],
        "manual_quotes_waiting": Quote.objects.filter(status=Quote.Status.MANUAL).count(),
        "unread_messages": ContactMessage.objects.filter(is_handled=False).count(),
        "rate_card_placeholder": bool(card and card.is_placeholder),
        "rate_card_version": card.version if card else None,
    })
