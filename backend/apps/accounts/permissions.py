from django.conf import settings
from django.core import signing
from rest_framework.permissions import BasePermission

PIN_TOKEN_SALT = "owner-pin-unlock"
PIN_TOKEN_HEADER = "HTTP_X_OWNER_PIN_TOKEN"


def make_pin_token(user) -> str:
    return signing.dumps({"uid": user.pk, "pin": user.owner_pin_hash[-12:]}, salt=PIN_TOKEN_SALT)


def pin_token_is_valid(request) -> bool:
    """True if the request carries a fresh, signed PIN token for *this* user.

    The token embeds the tail of the PIN hash, so changing the PIN instantly
    invalidates every older unlock token.
    """
    token = request.META.get(PIN_TOKEN_HEADER, "")
    user = request.user
    if not token or not user.is_authenticated or not user.is_owner:
        return False
    try:
        data = signing.loads(
            token, salt=PIN_TOKEN_SALT, max_age=settings.OWNER_PIN_TOKEN_MINUTES * 60
        )
    except signing.BadSignature:
        return False
    return data.get("uid") == user.pk and data.get("pin") == user.owner_pin_hash[-12:]


class IsOwner(BasePermission):
    message = "Only the owner can do this."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_owner)


class IsOwnerWithPin(BasePermission):
    """Owner role AND a valid, unexpired Owner-PIN unlock token (for Reports)."""

    message = "Owner PIN required."

    def has_permission(self, request, view):
        return pin_token_is_valid(request)
