import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from .ratecard import RateCardData, parse_rate_card


def new_token() -> str:
    return secrets.token_urlsafe(24)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class RateCard(models.Model):
    """Versioned and append-only: editing rates means creating a new version."""

    version = models.PositiveIntegerField(unique=True)
    data = models.JSONField()
    is_active = models.BooleanField(default=False)
    note = models.CharField(max_length=200, blank=True, help_text="What changed in this version")
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["-version"]

    def __str__(self) -> str:
        return f"Rate card v{self.version}{' (active)' if self.is_active else ''}"

    @property
    def parsed(self) -> RateCardData:
        return parse_rate_card(self.data)

    @property
    def is_placeholder(self) -> bool:
        return bool(self.data.get("is_placeholder"))

    @classmethod
    def active(cls) -> "RateCard":
        card = cls.objects.filter(is_active=True).order_by("-version").first()
        if card is None:
            raise cls.DoesNotExist("No active rate card. Run `manage.py seed_demo` or create one in the admin.")
        return card

    @classmethod
    def publish(cls, data: dict, note: str = "", user=None) -> "RateCard":
        """Validate and activate a new version. Old versions stay for existing quotes."""
        parse_rate_card(data)  # raises RateCardInvalid
        if "print3d" in data:
            from .print3d import parse_print_rates

            parse_print_rates(data)
        latest = cls.objects.order_by("-version").first()
        with transaction.atomic():
            cls.objects.filter(is_active=True).update(is_active=False)
            return cls.objects.create(
                version=(latest.version + 1) if latest else 1, data=data, is_active=True, note=note, created_by=user
            )

    def save(self, *args, **kwargs):
        if self.pk:
            old = RateCard.objects.filter(pk=self.pk).values_list("data", flat=True).first()
            if old is not None and old != self.data:
                raise ValueError("Rate cards are immutable; publish a new version instead.")
        super().save(*args, **kwargs)


class Upload(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Waiting for upload"
        READY = "READY", "Analysed"
        FAILED = "FAILED", "Failed"

    class Kind(models.TextChoices):
        GERBER = "gerber", "Gerber ZIP"
        MODEL = "model", "3D model"

    kind = models.CharField(max_length=10, choices=Kind.choices, default=Kind.GERBER)
    original_name = models.CharField(max_length=255)
    declared_size = models.PositiveIntegerField()
    size = models.PositiveIntegerField(null=True, blank=True)
    storage_key = models.CharField(max_length=300, unique=True)
    sha256 = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    error = models.CharField(max_length=500, blank=True)
    analysis = models.JSONField(null=True, blank=True)
    token_hash = models.CharField(max_length=64)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    is_locked = models.BooleanField(default=False, help_text="Locked once an order is placed")
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    analysed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.original_name} ({self.status})"

    def check_token(self, token: str | None) -> bool:
        return bool(token) and secrets.compare_digest(self.token_hash, hash_token(token))


def quote_expiry():
    return timezone.now() + timedelta(days=settings.QUOTE_VALID_DAYS)


class Quote(models.Model):
    class Status(models.TextChoices):
        PRICED = "PRICED", "Priced"
        MANUAL = "MANUAL", "Manual quote needed"
        MANUAL_PRICED = "MANUAL_PRICED", "Manually priced"
        ORDERED = "ORDERED", "Ordered"

    class Service(models.TextChoices):
        PCB = "pcb", "PCB fabrication"
        PRINT3D = "print3d", "3D printing"

    reference = models.CharField(max_length=20, unique=True)
    service = models.CharField(max_length=10, choices=Service.choices, default=Service.PCB)
    upload = models.ForeignKey(Upload, null=True, blank=True, on_delete=models.SET_NULL, related_name="quotes")
    spec = models.JSONField()
    result = models.JSONField()  # full QuoteResult incl. internal cost basis
    rate_card = models.ForeignKey(RateCard, on_delete=models.PROTECT, related_name="quotes")
    status = models.CharField(max_length=15, choices=Status.choices)
    email = models.EmailField(blank=True)
    notes = models.TextField(max_length=2000, blank=True)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    key_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(default=quote_expiry)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return self.reference

    @property
    def is_expired(self) -> bool:
        return timezone.now() > self.expires_at

    def check_key(self, key: str | None) -> bool:
        return bool(key) and secrets.compare_digest(self.key_hash, hash_token(key))

    @staticmethod
    def make_reference() -> str:
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I
        return "Q-" + "".join(secrets.choice(alphabet) for _ in range(8))
