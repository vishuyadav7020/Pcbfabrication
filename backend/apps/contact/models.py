from django.db import models


class ContactMessage(models.Model):
    class Topic(models.TextChoices):
        QUOTE = "quote", "Quote or pricing"
        ORDER = "order", "An existing order"
        DFM = "dfm", "DFM / engineering question"
        PARTNER = "partner", "Partnership"
        OTHER = "other", "Something else"

    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    company = models.CharField(max_length=160, blank=True)
    topic = models.CharField(max_length=20, choices=Topic.choices, default=Topic.OTHER)
    message = models.TextField(max_length=5000)
    consent = models.BooleanField(default=False)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_handled = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} <{self.email}> — {self.get_topic_display()}"
