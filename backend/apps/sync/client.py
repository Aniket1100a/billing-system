import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import SyncDevice, SyncOutbox


def post_json(path, payload, timeout=20):
    cloud_url = getattr(settings, "SYNC_CLOUD_URL", "").rstrip("/")
    token = getattr(settings, "SYNC_CLOUD_TOKEN", "")
    if not cloud_url:
        raise RuntimeError("SYNC_CLOUD_URL is not configured")
    if not token:
        raise RuntimeError("SYNC_CLOUD_TOKEN is not configured")

    request = Request(
        cloud_url + path,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "X-Sync-Token": token},
        method="POST",
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Cloud sync returned HTTP {exc.code}: {body}") from exc
    except URLError as exc:
        raise RuntimeError("Cloud is unreachable") from exc


def push_pending(device_id, batch_size=500):
    records = []
    pending = list(SyncOutbox.objects.filter(status__in=[SyncOutbox.STATUS_PENDING, SyncOutbox.STATUS_FAILED]).order_by("created_at")[:batch_size])
    if not pending:
        return {"accepted": 0, "status": "idle"}

    for item in pending:
        envelope = item.payload if isinstance(item.payload, dict) else {}
        records.append({
            "model": item.model_label,
            "sync_id": str(item.sync_id),
            "sync_version": item.sync_version,
            "source_device": device_id,
            "deleted_at": envelope.get("deleted_at"),
            "payload": envelope.get("payload", envelope),
        })

    result = post_json("/api/sync/push/", {"device_id": device_id, "records": records})
    accepted_ids = {str(value) for value in result.get("accepted", [])}
    rejected_by_id = {
        str(rejection["sync_id"]): rejection
        for rejection in result.get("rejected", [])
        if isinstance(rejection, dict) and rejection.get("sync_id")
    }

    device, _ = SyncDevice.objects.get_or_create(device_id=device_id, defaults={"name": "Local laptop"})
    device.last_pushed_at = timezone.now()
    device.save(update_fields=["last_pushed_at"])

    for item in pending:
        item.attempts += 1
        if str(item.sync_id) in accepted_ids:
            item.status = SyncOutbox.STATUS_SENT
            item.sent_at = timezone.now()
            item.last_error = ""
        else:
            item.status = SyncOutbox.STATUS_FAILED
            rejection = rejected_by_id.get(str(item.sync_id), {})
            missing = rejection.get("missing")
            if isinstance(missing, list) and missing:
                item.last_error = "Cloud is waiting for related records: " + ", ".join(map(str, missing))
            elif (
                rejection.get("status") == "conflict"
                and rejection.get("existing_version") is not None
                and rejection.get("incoming_version") is not None
            ):
                item.last_error = (
                    f"Conflict: cloud version {rejection['existing_version']} "
                    f"vs device version {rejection['incoming_version']} "
                    f"({rejection.get('reason', 'version mismatch')})"
                )
            else:
                item.last_error = str(
                    rejection.get("error")
                    or rejection.get("status")
                    or result.get("message")
                    or "Cloud did not accept the record"
                )
        item.save(update_fields=["attempts", "status", "sent_at", "last_error"])
    return result


def pull_changes(device_id):
    device, _ = SyncDevice.objects.get_or_create(device_id=device_id, defaults={"name": "Local laptop"})
    result = post_json("/api/sync/pull/", {"device_id": device_id, "after": device.last_pulled_at.isoformat() if device.last_pulled_at else None})

    from .service import apply_cloud_record

    accepted = 0
    for record in result.get("records", []):
        outcome = apply_cloud_record(record)
        if outcome["status"] == "accepted":
            accepted += 1

    device.last_pulled_at = timezone.now()
    if result.get("checkpoint"):
        device.last_pulled_at = parse_datetime(result["checkpoint"])
    device.last_error = ""
    device.save(update_fields=["last_pulled_at", "last_error"])
    return {"accepted": accepted, "received": len(result.get("records", []))}
