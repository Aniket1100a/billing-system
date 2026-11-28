from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import ProtectedError
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def friendly_exception_handler(exc, context):
    """Turn Django validation / protected-delete errors into clean 400 responses
    with a single human-readable `detail` message the UI can show as-is."""
    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, "message_dict"):
            return Response(exc.message_dict, status=status.HTTP_400_BAD_REQUEST)
        return Response({"detail": " ".join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
    if isinstance(exc, ProtectedError):
        return Response(
            {"detail": "This record is already used elsewhere, so it cannot be deleted."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    return exception_handler(exc, context)
