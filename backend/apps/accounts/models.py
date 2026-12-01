"""Users sign in with an emailed one-time code (Phase 3); no passwords for customers.

Defined in Phase 1 because a custom user model must exist before the first
migration.
"""

import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra):
        if not email:
            raise ValueError("email is required")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, role=User.Role.ADMIN)
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        CUSTOMER = "CUSTOMER"
        ADMIN = "ADMIN"

    email = models.EmailField(unique=True)
    name = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    company = models.CharField(max_length=160, blank=True)
    gstin = models.CharField(max_length=15, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.CUSTOMER)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)  # Django admin access only
    # DPDP Act: record of explicit consent given at signup
    consent_at = models.DateTimeField(null=True, blank=True)
    consent_version = models.CharField(max_length=20, blank=True)
    keep_files = models.BooleanField(default=False, help_text="Opt out of 12-month file deletion")
    pay_later_approved = models.BooleanField(default=False, help_text="Approved business customer: may pay by bank transfer after ordering")
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    @property
    def is_admin(self) -> bool:
        return self.role == self.Role.ADMIN

    def __str__(self) -> str:
        return self.email


class LoginCode(models.Model):
    """A one-time sign-in code sent by email. Only a hash is stored."""

    TTL = timedelta(minutes=10)
    MAX_ATTEMPTS = 5

    email = models.EmailField(db_index=True)
    code_hash = models.CharField(max_length=64)
    attempts = models.PositiveSmallIntegerField(default=0)
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @staticmethod
    def hash(email: str, code: str) -> str:
        return hashlib.sha256(f"{email.lower()}:{code}".encode()).hexdigest()

    @classmethod
    def issue(cls, email: str, ip: str | None = None) -> str:
        email = email.lower()
        cls.objects.filter(email=email, used=False).update(used=True)  # only the newest code works
        code = f"{secrets.randbelow(1_000_000):06d}"
        cls.objects.create(email=email, code_hash=cls.hash(email, code), ip_address=ip)
        return code

    @property
    def expired(self) -> bool:
        return timezone.now() > self.created_at + self.TTL


class Address(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    name = models.CharField(max_length=120)
    company = models.CharField(max_length=160, blank=True)
    phone = models.CharField(max_length=20)
    line1 = models.CharField(max_length=200)
    line2 = models.CharField(max_length=200, blank=True)
    city = models.CharField(max_length=80)
    state_code = models.CharField(max_length=2)
    pincode = models.CharField(max_length=6)
    gstin = models.CharField(max_length=15, blank=True)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-is_default", "-created_at"]

    def __str__(self) -> str:
        return f"{self.name}, {self.city} {self.pincode}"

    def snapshot(self) -> dict:
        from .india import STATES

        return {
            "name": self.name, "company": self.company, "phone": self.phone, "line1": self.line1,
            "line2": self.line2, "city": self.city, "state_code": self.state_code,
            "state": STATES.get(self.state_code, ""), "pincode": self.pincode, "gstin": self.gstin,
        }
