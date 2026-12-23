from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models
from django.utils import timezone

from .validators import validate_owner_pin_format
from apps.sync.models import SyncMixin


class Role(models.TextChoices):
    OWNER = "OWNER", "Owner"
    STAFF = "STAFF", "Staff"


class AppUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        # Anyone created from the command line as a superuser is the shop OWNER.
        extra_fields.setdefault("role", Role.OWNER)
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STAFF)

    # Owner PIN (unlocks Reports). Stored hashed, never in plain text.
    owner_pin_hash = models.CharField(max_length=128, blank=True, default="")
    failed_pin_attempts = models.PositiveSmallIntegerField(default=0)
    pin_locked_until = models.DateTimeField(null=True, blank=True)

    # Brute-force protection for the password login.
    failed_login_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    objects = AppUserManager()

    @property
    def is_owner(self) -> bool:
        return self.role == Role.OWNER

    # ---- password-login lockout ----
    def is_login_locked(self) -> bool:
        return bool(self.locked_until and self.locked_until > timezone.now())

    def register_failed_login(self) -> None:
        self.failed_login_attempts += 1
        if self.failed_login_attempts >= settings.MAX_FAILED_LOGINS:
            self.locked_until = timezone.now() + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
            self.failed_login_attempts = 0
        self.save(update_fields=["failed_login_attempts", "locked_until"])

    def register_successful_login(self) -> None:
        if self.failed_login_attempts or self.locked_until:
            self.failed_login_attempts = 0
            self.locked_until = None
            self.save(update_fields=["failed_login_attempts", "locked_until"])

    # ---- owner PIN ----
    @property
    def has_owner_pin(self) -> bool:
        return bool(self.owner_pin_hash)

    def set_owner_pin(self, raw_pin: str) -> None:
        validate_owner_pin_format(raw_pin)
        self.owner_pin_hash = make_password(raw_pin)
        self.failed_pin_attempts = 0
        self.pin_locked_until = None
        self.save(update_fields=["owner_pin_hash", "failed_pin_attempts", "pin_locked_until"])

    def is_pin_locked(self) -> bool:
        return bool(self.pin_locked_until and self.pin_locked_until > timezone.now())

    def check_owner_pin(self, raw_pin: str) -> bool:
        """Verify the PIN and keep the failed-attempt counter up to date."""
        if not self.has_owner_pin or self.is_pin_locked():
            return False
        if check_password(raw_pin or "", self.owner_pin_hash):
            if self.failed_pin_attempts or self.pin_locked_until:
                self.failed_pin_attempts = 0
                self.pin_locked_until = None
                self.save(update_fields=["failed_pin_attempts", "pin_locked_until"])
            return True
        self.failed_pin_attempts += 1
        if self.failed_pin_attempts >= settings.MAX_FAILED_PINS:
            self.pin_locked_until = timezone.now() + timedelta(minutes=settings.PIN_LOCK_MINUTES)
            self.failed_pin_attempts = 0
        self.save(update_fields=["failed_pin_attempts", "pin_locked_until"])
        return False


class ShopSettings(SyncMixin, models.Model):
    """Single-row table holding the shop profile and bill-number counters."""

    shop_name = models.CharField(max_length=150, default="My Shop")
    address = models.TextField(blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    gstin = models.CharField(max_length=15, blank=True, default="")

    non_gst_prefix = models.CharField(max_length=10, default="EST-")
    gst_prefix = models.CharField(max_length=10, default="INV-")
    # Running counters (used with select_for_update when billing is built in Phase 3)
    next_non_gst_number = models.PositiveIntegerField(default=1001)
    next_gst_number = models.PositiveIntegerField(default=1)

    class Meta:
        verbose_name = "Shop settings"
        verbose_name_plural = "Shop settings"

    def __str__(self) -> str:
        return self.shop_name

    def save(self, *args, **kwargs):
        self.pk = 1  # enforce singleton
        super().save(*args, **kwargs)

    @classmethod
    def load(cls) -> "ShopSettings":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj
