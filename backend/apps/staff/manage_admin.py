"""Staff CRUD: couriers, partner fabs, capabilities, FAQs, holidays, site settings, rate cards,
manual quotes, customers and contact messages."""

from bson import ObjectId
from bson.errors import InvalidId
from django.db.models import Avg, Count
from django.utils import timezone
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.catalog.models import FAQ, Capability, Holiday, SiteSettings
from apps.contact.models import ContactMessage
from apps.orders.models import Order
from apps.quotes.models import Quote, RateCard, hash_token, new_token, quote_expiry
from apps.quotes.print3d import model_from, price_print_manual, spec_from_dict
from apps.quotes.pricing import Spec, price_manual
from apps.quotes.services_catalog import summary, title
from apps.quotes.ratecard import RateCardInvalid
from apps.quotes.services import holidays

from .models import Courier, PartnerFab
from .permissions import IsStaffAdmin


class ObjectIdLookupMixin:
    """Look up by ObjectId string and answer 404 (not 500) for malformed ids."""

    def get_object(self):
        try:
            obj = self.get_queryset().get(pk=ObjectId(self.kwargs["pk"]))
        except (InvalidId, self.get_queryset().model.DoesNotExist):
            raise NotFound() from None
        self.check_object_permissions(self.request, obj)
        return obj


class StaffViewSet(ObjectIdLookupMixin, viewsets.ModelViewSet):
    permission_classes = [IsStaffAdmin]
    pagination_class = None


# ---- couriers -----------------------------------------------------------------
class CourierSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source="pk", read_only=True)
    orders = serializers.SerializerMethodField()
    example_url = serializers.SerializerMethodField()

    class Meta:
        model = Courier
        fields = ["id", "name", "tracking_url_template", "phone", "notes", "is_active", "orders", "example_url"]

    def get_orders(self, obj) -> int:
        return Order.objects.filter(courier_ref=obj).count()

    def get_example_url(self, obj) -> str:
        return obj.tracking_url("ABC123")

    def validate_name(self, v):
        v = v.strip()
        qs = Courier.objects.filter(name__iexact=v)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A courier with this name already exists.")
        return v

    def validate_tracking_url_template(self, v):
        v = v.strip()
        if v and (not v.startswith(("https://", "http://")) or "{tracking}" not in v):
            raise serializers.ValidationError(
                "Use a full link containing {tracking}, e.g. https://example.com/track/{tracking}")
        return v


class CourierViewSet(StaffViewSet):
    serializer_class = CourierSerializer

    def get_queryset(self):
        qs = Courier.objects.all()
        if self.request.query_params.get("active") == "1":
            qs = qs.filter(is_active=True)
        return qs

    def destroy(self, request, *args, **kwargs):
        """Remove a courier. If orders used it, deactivate instead so their history stays intact."""
        c = self.get_object()
        used = Order.objects.filter(courier_ref=c).count()
        if used:
            c.is_active = False
            c.save(update_fields=["is_active"])
            return Response({"removed": False, "deactivated": True,
                             "message": f"{c.name} is used by {used} order(s), so it was hidden instead of deleted."})
        c.delete()
        return Response({"removed": True, "deactivated": False, "message": "Courier removed."})


# ---- partner fabs ---------------------------------------------------------------
class PartnerFabSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source="pk", read_only=True)
    rating_avg = serializers.SerializerMethodField()
    rating_count = serializers.SerializerMethodField()
    orders = serializers.SerializerMethodField()

    class Meta:
        model = PartnerFab
        fields = ["id", "name", "contact_name", "email", "phone", "country", "lanes", "capabilities",
                  "lead_time_days", "notes", "is_active", "rating_avg", "rating_count", "orders"]

    def validate_lanes(self, v):
        if not isinstance(v, list) or not v or any(x not in ("express", "economy", "fdm", "resin") for x in v):
            raise serializers.ValidationError("Choose at least one service: PCB express/economy, FDM or resin printing.")
        return sorted(set(v))

    def get_rating_avg(self, obj):
        avg = obj.ratings.aggregate(a=Avg("score"))["a"]
        return round(avg, 1) if avg else None

    def get_rating_count(self, obj) -> int:
        return obj.ratings.count()

    def get_orders(self, obj) -> int:
        return Order.objects.filter(partner_fab=obj).count()


class PartnerFabViewSet(StaffViewSet):
    serializer_class = PartnerFabSerializer
    queryset = PartnerFab.objects.all()

    def destroy(self, request, *args, **kwargs):
        fab = self.get_object()
        if Order.objects.filter(partner_fab=fab).exists():
            fab.is_active = False
            fab.save(update_fields=["is_active"])
            return Response({"removed": False, "deactivated": True,
                             "message": f"{fab.name} has orders, so it was marked inactive instead of deleted."})
        fab.delete()
        return Response({"removed": True, "deactivated": False, "message": "Partner fab removed."})


# ---- content: capabilities, FAQ, holidays ------------------------------------------
class CapabilitySerializer(serializers.ModelSerializer):
    id = serializers.CharField(source="pk", read_only=True)

    class Meta:
        model = Capability
        fields = ["id", "category", "parameter", "value", "notes", "sort_order", "is_active"]


class CapabilityViewSet(StaffViewSet):
    serializer_class = CapabilitySerializer
    queryset = Capability.objects.all()


class FAQSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source="pk", read_only=True)

    class Meta:
        model = FAQ
        fields = ["id", "question", "answer", "category", "sort_order", "is_published", "show_on_home"]


class FAQViewSet(StaffViewSet):
    serializer_class = FAQSerializer
    queryset = FAQ.objects.all()


class HolidaySerializer(serializers.ModelSerializer):
    id = serializers.CharField(source="pk", read_only=True)

    class Meta:
        model = Holiday
        fields = ["id", "date", "name"]

    def validate_date(self, v):
        qs = Holiday.objects.filter(date=v)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("That date is already a holiday.")
        if v.weekday() == 6:
            raise serializers.ValidationError("Sundays are always non-working days; no need to add them.")
        return v


class HolidayViewSet(StaffViewSet):
    serializer_class = HolidaySerializer

    def get_queryset(self):
        qs = Holiday.objects.all()
        if self.request.query_params.get("upcoming") == "1":
            qs = qs.filter(date__gte=timezone.localdate())
        return qs


# ---- business details (site settings) -------------------------------------------------
class SiteSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = SiteSettings
        exclude = ["id", "updated_at"]

    def validate_gstin(self, v):
        from apps.accounts.serializers import clean_gstin

        return clean_gstin(v)


@api_view(["GET", "PATCH"])
@permission_classes([IsStaffAdmin])
def site_settings(request):
    s = SiteSettings.load()
    if s is None:
        raise NotFound()
    if request.method == "PATCH":
        ser = SiteSettingsSerializer(s, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
    return Response(SiteSettingsSerializer(s).data)


# ---- rate cards ------------------------------------------------------------------------
def card_json(c: RateCard, full=False) -> dict:
    d = {"id": str(c.pk), "version": c.version, "is_active": c.is_active, "note": c.note,
         "created_at": c.created_at, "created_by": c.created_by.email if c.created_by else None,
         "is_placeholder": c.is_placeholder, "quotes": c.quotes.count()}
    if full:
        d["data"] = c.data
    return d


@api_view(["GET", "POST"])
@permission_classes([IsStaffAdmin])
def rate_cards(request):
    if request.method == "POST":
        data, note = request.data.get("data"), str(request.data.get("note", "")).strip()
        if not note:
            raise ValidationError({"note": ["Describe what changed, e.g. “Express 2-layer price rise”."]})
        try:
            card = RateCard.publish(data, note=note[:200], user=request.user)
        except RateCardInvalid as exc:
            return Response({"error": f"The rate card isn't valid: {exc}", "fields": {"data": [str(exc)]}}, status=400)
        return Response(card_json(card, full=True), status=status.HTTP_201_CREATED)
    cards = RateCard.objects.select_related("created_by").all()
    return Response({"active": card_json(RateCard.active(), full=True), "history": [card_json(c) for c in cards]})


@api_view(["GET"])
@permission_classes([IsStaffAdmin])
def rate_card_detail(request, version):
    try:
        return Response(card_json(RateCard.objects.get(version=int(version)), full=True))
    except (ValueError, RateCard.DoesNotExist):
        raise NotFound() from None


# ---- manual quotes ------------------------------------------------------------------
def manual_quote_json(q: Quote) -> dict:
    return {"id": str(q.pk), "reference": q.reference, "status": q.status, "email": q.email or (q.owner.email if q.owner else ""),
            "service": q.service, "title": title(q.spec, q.upload.analysis if q.upload else None),
            "summary": summary(q.spec, q.upload.analysis if q.upload else None),
            "spec": q.spec, "reasons": q.result.get("manual_reasons", []), "notes": q.notes,
            "analysis": q.upload.analysis if q.upload else None, "upload_id": str(q.upload_id) if q.upload_id else None,
            "created_at": q.created_at, "manual": q.result.get("manual")}


@api_view(["GET"])
@permission_classes([IsStaffAdmin])
def manual_quotes(request):
    show = request.query_params.get("show", "waiting")
    statuses = [Quote.Status.MANUAL] if show == "waiting" else [Quote.Status.MANUAL, Quote.Status.MANUAL_PRICED]
    qs = Quote.objects.select_related("upload", "owner").filter(status__in=statuses)
    return Response([manual_quote_json(q) for q in qs])


class ManualPriceInput(serializers.Serializer):
    goods_amount = serializers.IntegerField(min_value=100, help_text="Paise, excl. GST and shipping, incl. our margin")
    cost_estimate = serializers.IntegerField(min_value=0, required=False, default=0)
    label = serializers.CharField(max_length=200, required=False, default="")
    dispatch_days = serializers.IntegerField(min_value=1, max_value=90)


@api_view(["POST"])
@permission_classes([IsStaffAdmin])
def manual_price(request, pk):
    try:
        q = Quote.objects.select_related("upload").get(pk=ObjectId(pk))
    except (InvalidId, Quote.DoesNotExist):
        raise NotFound() from None
    if q.status not in (Quote.Status.MANUAL, Quote.Status.MANUAL_PRICED):
        return Response({"error": "Only quotes waiting for a manual price can be priced here."}, status=400)
    ser = ManualPriceInput(data=request.data)
    ser.is_valid(raise_exception=True)
    d = ser.validated_data
    card = RateCard.active()
    if q.service == Quote.Service.PRINT3D:
        pspec = spec_from_dict(q.spec)
        label = d["label"] or f"3D printing (manual quote): {pspec.quantity} × {pspec.material} part"
        try:
            result = price_print_manual(pspec, model_from(q.upload.analysis), card.data, d["goods_amount"], label,
                                        d["dispatch_days"], d["cost_estimate"], holidays(), timezone.now())
        except ValueError as exc:
            raise ValidationError({"spec": [str(exc)]}) from None
    else:
        spec = Spec(**{k: v for k, v in q.spec.items() if k in Spec.__dataclass_fields__})
        label = d["label"] or f"PCB fabrication (manual quote): {spec.quantity} × {spec.layers}-layer {spec.width_mm} × {spec.height_mm} mm"
        result = price_manual(spec, card.parsed, d["goods_amount"], label, d["dispatch_days"], d["cost_estimate"],
                              holidays(), timezone.now())
    key = new_token()
    q.result = {**result.to_json(internal=True), "manual_reasons": q.result.get("manual_reasons", []),
                "manual": {"goods_amount": d["goods_amount"], "cost_estimate": d["cost_estimate"], "label": label,
                           "dispatch_days": d["dispatch_days"], "priced_by": request.user.email,
                           "priced_at": timezone.now().isoformat()}}
    q.status = Quote.Status.MANUAL_PRICED
    q.rate_card = card
    q.key_hash = hash_token(key)  # fresh link for the customer (old link stops working)
    q.expires_at = quote_expiry()
    q.save()
    return Response({**manual_quote_json(q), "customer_link": f"/quote/saved/{q.pk}?key={key}",
                     "total": result.total})


# ---- customers & messages --------------------------------------------------------------
@api_view(["GET"])
@permission_classes([IsStaffAdmin])
def customers(request):
    qs = User.objects.all().order_by("-date_joined")
    if q := request.query_params.get("q", "").strip():
        from django.db.models import Q
        qs = qs.filter(Q(email__icontains=q) | Q(name__icontains=q) | Q(company__icontains=q))
    rows = []
    for u in qs[:500]:
        orders = Order.objects.filter(user=u).exclude(status__in=["CANCELLED", "REFUNDED"])
        rows.append({"id": str(u.pk), "email": u.email, "name": u.name, "company": u.company, "phone": u.phone,
                     "gstin": u.gstin, "role": u.role, "pay_later_approved": u.pay_later_approved,
                     "is_active": u.is_active, "date_joined": u.date_joined, "orders": orders.count(),
                     "spent": sum(o.total for o in orders)})
    return Response(rows)


class CustomerPatch(serializers.Serializer):
    pay_later_approved = serializers.BooleanField(required=False)
    is_active = serializers.BooleanField(required=False)


@api_view(["PATCH"])
@permission_classes([IsStaffAdmin])
def customer_patch(request, pk):
    try:
        u = User.objects.get(pk=ObjectId(pk))
    except (InvalidId, User.DoesNotExist):
        raise NotFound() from None
    ser = CustomerPatch(data=request.data)
    ser.is_valid(raise_exception=True)
    if u.pk == request.user.pk and ser.validated_data.get("is_active") is False:
        return Response({"error": "You can't disable your own account."}, status=400)
    for k, v in ser.validated_data.items():
        setattr(u, k, v)
    u.save()
    return Response({"id": str(u.pk), "pay_later_approved": u.pay_later_approved, "is_active": u.is_active})


class MessageSerializer(serializers.ModelSerializer):
    id = serializers.CharField(source="pk", read_only=True)
    topic_label = serializers.CharField(source="get_topic_display", read_only=True)

    class Meta:
        model = ContactMessage
        fields = ["id", "name", "email", "phone", "company", "topic", "topic_label", "message", "created_at", "is_handled"]
        read_only_fields = ["name", "email", "phone", "company", "topic", "message", "created_at"]


class MessageViewSet(ObjectIdLookupMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsStaffAdmin]
    serializer_class = MessageSerializer
    pagination_class = None

    def get_queryset(self):
        qs = ContactMessage.objects.all()
        if self.request.query_params.get("open") == "1":
            qs = qs.filter(is_handled=False)
        return qs
