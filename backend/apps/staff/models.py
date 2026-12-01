from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class PartnerFab(models.Model):
    """A factory Tamric PCBs places orders with."""

    name = models.CharField(max_length=120, unique=True)
    contact_name = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    country = models.CharField(max_length=60, default="India")
    lanes = models.JSONField(default=list, help_text='Lanes served, e.g. ["express"] or ["economy"]')
    capabilities = models.TextField(blank=True, help_text="Max layers, min trace/drill, finishes...")
    lead_time_days = models.PositiveSmallIntegerField(default=5)
    notes = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class FabRating(models.Model):
    """Quality rating of a partner fab for one order's batch."""

    fab = models.ForeignKey(PartnerFab, on_delete=models.CASCADE, related_name="ratings")
    order = models.OneToOneField("orders.Order", on_delete=models.CASCADE, related_name="fab_rating")
    score = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    notes = models.TextField(blank=True)
    rated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)


class Courier(models.Model):
    """Couriers staff can choose when shipping. Removing a used courier just deactivates it."""

    name = models.CharField(max_length=80, unique=True)
    tracking_url_template = models.CharField(
        max_length=300, blank=True,
        help_text="Link with {tracking} where the tracking number goes, e.g. https://example.com/track/{tracking}",
    )
    phone = models.CharField(max_length=30, blank=True)
    notes = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def tracking_url(self, number: str) -> str:
        from urllib.parse import quote

        if not self.tracking_url_template or not number:
            return ""
        return self.tracking_url_template.replace("{tracking}", quote(number.strip(), safe=""))
