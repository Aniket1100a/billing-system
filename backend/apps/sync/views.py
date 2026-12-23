from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import SyncDevice
from .service import SYNC_ORDER, sync_payload, get_sync_model


class SyncTokenPermission:
    def has_permission(self, request, view):
        configured = getattr(settings, "SYNC_CLOUD_TOKEN", "")
        supplied = request.headers.get("X-Sync-Token", "")
        return bool(configured and supplied == configured)


class SyncPushView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        if not SyncTokenPermission().has_permission(request, self):
            return Response({"detail": "Invalid sync token"}, status=401)

        device_id = str(request.data.get("device_id", "")).strip()
        if not device_id:
            return Response({"detail": "device_id is required"}, status=400)
        device, _ = SyncDevice.objects.update_or_create(device_id=device_id, defaults={"last_error": ""})

        accepted = []
        rejected = []
        from .service import apply_cloud_record

        for record in request.data.get("records", []):
            try:
                result = apply_cloud_record(record)
                if result["status"] == "accepted":
                    accepted.append(record["sync_id"])
                else:
                    rejection = {"sync_id": record["sync_id"], "status": result["status"]}
                    if result.get("missing"):
                        rejection["missing"] = result["missing"]
                    if result.get("error"):
                        rejection["error"] = str(result["error"])
                    for key in ("reason", "existing_version", "incoming_version"):
                        if key in result:
                            rejection[key] = result[key]
                    rejected.append(rejection)
            except Exception as exc:
                rejected.append({"sync_id": record.get("sync_id"), "error": str(exc)})

        device.last_pushed_at = timezone.now()
        device.save(update_fields=["last_pushed_at"])
        return Response({"accepted": accepted, "rejected": rejected})


class SyncPullView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        if not SyncTokenPermission().has_permission(request, self):
            return Response({"detail": "Invalid sync token"}, status=401)

        device_id = str(request.data.get("device_id", "")).strip()
        if not device_id:
            return Response({"detail": "device_id is required"}, status=400)

        SyncDevice.objects.update_or_create(device_id=device_id, defaults={"is_active": True})
        after = parse_datetime(request.data.get("after")) if request.data.get("after") else None
        checkpoint = timezone.now()
        records = []

        for model_label in SYNC_ORDER:
            model = get_sync_model(model_label)
            qs = model.objects.all()
            if after:
                qs = qs.filter(sync_updated_at__gt=after)
            for instance in qs.order_by("sync_updated_at", "pk")[:5000]:
                records.append(sync_payload(instance))

        return Response({"checkpoint": checkpoint.isoformat(), "records": records})


class SyncStatusView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request):
        from .models import SyncOutbox, SyncConflict
        device_id = getattr(settings, "SYNC_DEVICE_ID", "")
        try:
            device = SyncDevice.objects.filter(device_id=device_id).first() if device_id else None
            failed = SyncOutbox.objects.filter(status=SyncOutbox.STATUS_FAILED).count()
            pending = SyncOutbox.objects.filter(status__in=[SyncOutbox.STATUS_PENDING, SyncOutbox.STATUS_FAILED]).count()
            conflicts = SyncConflict.objects.filter(resolved=False).count()
        except Exception:
            return Response({
                "device_id": device_id,
                "pending": None,
                "failed": None,
                "conflicts": None,
                "cloud_configured": bool(getattr(settings, "SYNC_CLOUD_URL", "") and getattr(settings, "SYNC_CLOUD_TOKEN", "")),
                "database_available": False,
                "last_pushed_at": None,
                "last_pulled_at": None,
                "last_error": "Cloud database is unreachable",
            })
        return Response({
            "device_id": device_id,
            "pending": pending,
            "failed": failed,
            "conflicts": conflicts,
            "cloud_configured": bool(getattr(settings, "SYNC_CLOUD_URL", "") and getattr(settings, "SYNC_CLOUD_TOKEN", "")),
            "database_available": True,
            "last_pushed_at": device.last_pushed_at.isoformat() if device and device.last_pushed_at else None,
            "last_pulled_at": device.last_pulled_at.isoformat() if device and device.last_pulled_at else None,
            "last_error": device.last_error if device else "",
        })
