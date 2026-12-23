import re

from django.core.exceptions import ValidationError


def normalize_phone(value: str) -> str:
    """Return a clean 10-digit Indian mobile number.

    Accepts '98765 43210', '+91 98765-43210', '09876543210', '919876543210'.
    Raises ValidationError if it is not a valid 10-digit number.
    """
    digits = re.sub(r"\D", "", value or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise ValidationError("Enter a valid 10-digit mobile number (WhatsApp number).")
    return digits


def validate_phone(value: str) -> None:
    normalize_phone(value)


def validate_owner_pin_format(pin: str) -> None:
    if not re.fullmatch(r"\d{4,6}", pin or ""):
        raise ValidationError("PIN must be 4 to 6 digits.")


def validate_unique_phone(model, value: str, instance=None, label: str = "record") -> str:
    """Normalise a phone and make sure no other row of `model` already uses it."""
    phone = normalize_phone(value)
    qs = model.objects.filter(phone=phone)
    if instance is not None and instance.pk:
        qs = qs.exclude(pk=instance.pk)
    existing = qs.first()
    if existing:
        raise ValidationError(f"This number already belongs to {label} '{existing.name}'.")
    return phone
