"""Admin-editable site content: business details, capabilities, FAQ, holidays."""

from django.db import models


class SiteSettings(models.Model):
    """Single document holding business details. Use SiteSettings.load()."""

    legal_name = models.CharField(max_length=200)
    brand_name = models.CharField(max_length=60, default="Tamric PCBs")
    gstin = models.CharField(max_length=15, blank=True)
    address_line1 = models.CharField(max_length=200, blank=True)
    address_line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=80, default="Gurugram")
    state = models.CharField(max_length=80, default="Haryana")
    state_code = models.CharField(max_length=2, default="06")  # GST state code
    pincode = models.CharField(max_length=6, blank=True)
    email = models.EmailField()
    whatsapp = models.CharField(max_length=20, help_text="Digits only with country code, e.g. 918447685442")
    phone_display = models.CharField(max_length=30, blank=True)
    domain = models.CharField(max_length=120, blank=True)
    # Shown to customers who choose bank transfer
    bank_account_name = models.CharField(max_length=160, blank=True)
    bank_name = models.CharField(max_length=120, blank=True)
    bank_account_number = models.CharField(max_length=40, blank=True)
    bank_ifsc = models.CharField(max_length=11, blank=True)
    upi_id = models.CharField(max_length=80, blank=True)
    is_placeholder = models.BooleanField(
        default=True, help_text="True while any business details are still placeholders"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = verbose_name_plural = "Site settings"

    def __str__(self) -> str:
        return self.legal_name

    @classmethod
    def load(cls) -> "SiteSettings | None":
        return cls.objects.order_by("-updated_at").first()


class Capability(models.Model):
    category = models.CharField(max_length=60)
    parameter = models.CharField(max_length=120)
    value = models.CharField(max_length=200)
    notes = models.CharField(max_length=200, blank=True)
    sort_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort_order", "category", "parameter"]
        verbose_name_plural = "capabilities"

    def __str__(self) -> str:
        return f"{self.category}: {self.parameter}"


class FAQ(models.Model):
    question = models.CharField(max_length=250)
    answer = models.TextField()
    category = models.CharField(max_length=60, default="General")
    sort_order = models.PositiveIntegerField(default=0)
    is_published = models.BooleanField(default=True)
    show_on_home = models.BooleanField(default=False)

    class Meta:
        ordering = ["sort_order", "id"]
        verbose_name = "FAQ"
        verbose_name_plural = "FAQs"

    def __str__(self) -> str:
        return self.question


class Holiday(models.Model):
    """Non-working days excluded from dispatch-date estimates (Sundays always are)."""

    date = models.DateField(unique=True)
    name = models.CharField(max_length=120)

    class Meta:
        ordering = ["date"]

    def __str__(self) -> str:
        return f"{self.date} {self.name}"
