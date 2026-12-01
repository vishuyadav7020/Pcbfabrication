from django.conf import settings
from django.db import models


class OrderStatus(models.TextChoices):
    PENDING_DFM = "PENDING_DFM", "Awaiting DFM review"
    DFM_ISSUES = "DFM_ISSUES", "DFM issues found"
    APPROVED = "APPROVED", "Approved for fabrication"
    IN_FABRICATION = "IN_FABRICATION", "In fabrication"
    QC_INSPECTION = "QC_INSPECTION", "Incoming inspection"
    SHIPPED = "SHIPPED", "Shipped"
    DELIVERED = "DELIVERED", "Delivered"
    CANCELLED = "CANCELLED", "Cancelled"
    REFUNDED = "REFUNDED", "Refunded"


class PaymentMethod(models.TextChoices):
    RAZORPAY = "razorpay", "Online payment (UPI, card, netbanking)"
    BANK_TRANSFER = "bank_transfer", "Bank transfer / pay later"


class PaymentStatus(models.TextChoices):
    PENDING = "PENDING", "Awaiting payment"
    PAID = "PAID", "Paid"
    REFUNDED = "REFUNDED", "Refunded"


class Order(models.Model):
    reference = models.CharField(max_length=20, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    quote = models.OneToOneField("quotes.Quote", on_delete=models.PROTECT, related_name="order")
    upload = models.ForeignKey("quotes.Upload", on_delete=models.PROTECT, related_name="orders",
                               help_text="Current files (changes when the customer re-uploads)")
    file_revisions = models.JSONField(default=list)  # [{upload_id, filename, at, note}]
    rate_card = models.ForeignKey("quotes.RateCard", on_delete=models.PROTECT, related_name="orders")
    spec = models.JSONField()
    price = models.JSONField()  # QuoteResult incl. internal cost basis
    total = models.PositiveBigIntegerField()  # paise, incl. GST and shipping
    status = models.CharField(max_length=20, choices=OrderStatus.choices, default=OrderStatus.PENDING_DFM)
    payment_method = models.CharField(max_length=20, choices=PaymentMethod.choices)
    payment_status = models.CharField(max_length=10, choices=PaymentStatus.choices, default=PaymentStatus.PENDING)
    shipping_address = models.JSONField()
    billing_address = models.JSONField()
    gstin = models.CharField(max_length=15, blank=True)
    customer_notes = models.TextField(max_length=2000, blank=True)
    dispatch_estimate = models.DateField(null=True, blank=True)
    # Shipping (set by staff). `courier` keeps the name as shipped even if the courier is later removed.
    courier = models.CharField(max_length=80, blank=True)
    courier_ref = models.ForeignKey("staff.Courier", null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    tracking_number = models.CharField(max_length=80, blank=True)
    tracking_url = models.URLField(blank=True, max_length=400)
    shipping_cost = models.PositiveBigIntegerField(null=True, blank=True, help_text="Actual courier cost, paise")
    shipped_at = models.DateTimeField(null=True, blank=True)
    # Fabrication (set by staff)
    partner_fab = models.ForeignKey("staff.PartnerFab", null=True, blank=True, on_delete=models.PROTECT, related_name="orders")
    fab_order_number = models.CharField(max_length=80, blank=True)
    fab_cost = models.PositiveBigIntegerField(null=True, blank=True, help_text="What the fab charges us, paise")
    fab_expected_date = models.DateField(null=True, blank=True)
    # Payment (set by staff until Razorpay)
    paid_at = models.DateTimeField(null=True, blank=True)
    payment_reference = models.CharField(max_length=120, blank=True)
    idempotency_key = models.CharField(max_length=120, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.reference


class OrderEvent(models.Model):
    """Audit log: every status change, with time and who made it."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="events")
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    note = models.CharField(max_length=500, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    actor_role = models.CharField(max_length=10)  # CUSTOMER | ADMIN | SYSTEM
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class DfmComment(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    author_role = models.CharField(max_length=10)  # CUSTOMER | ADMIN
    body = models.TextField(max_length=5000)
    attachment_key = models.CharField(max_length=300, blank=True)  # screenshot in object storage
    attachment_name = models.CharField(max_length=200, blank=True)
    is_internal = models.BooleanField(default=False, help_text="Internal notes are never shown to the customer")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
