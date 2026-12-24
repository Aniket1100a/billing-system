import json
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from django.apps import apps
from django.conf import settings
from django.db import transaction
from django.db.models import ForeignKey
from django.utils import timezone
from django.utils.dateparse import parse_datetime


SYNC_ORDER = [
    "inventory.category",
    "billing.customer",
    "inventory.supplier",
    "inventory.product",
    "accounts.shopsettings",
    "inventory.purchase",
    "inventory.purchaseitem",
    "billing.bill",
    "billing.billitem",
    "billing.payment",
    "billing.paymentallocation",
    "inventory.supplierpayment",
    "inventory.supplierpaymentallocation",
    "inventory.stockmovement",
    "billing.salesreturn",
    "billing.salesreturnitem",
]


def json_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, (Decimal, UUID)):
        return str(value)
    return value


def serialize_instance(instance):
    payload = {}
    for field in instance._meta.concrete_fields:
        if field.primary_key or field.name in {
            "sync_id", "sync_version", "sync_updated_at", "deleted_at", "source_device"
        }:
            continue
        if field.name == "created_by" or field.name == "cancelled_by":
            continue
        if isinstance(field, ForeignKey):
            related_id = getattr(instance, field.attname)
            if related_id is None:
                payload[field.name] = None
            else:
                try:
                    payload[field.name] = str(getattr(field.remote_field.model.objects.get(pk=related_id), "sync_id"))
                except field.remote_field.model.DoesNotExist:
                    payload[field.name] = None
            continue
        payload[field.name] = json_value(getattr(instance, field.name))
    return payload


def get_sync_model(model_label):
    app_label, model_name = model_label.lower().split(".", 1)
    return apps.get_model(app_label, model_name)


def sync_payload(instance):
    return {
        "model": instance._meta.app_label + "." + instance._meta.model_name,
        "sync_id": str(instance.sync_id),
        "sync_version": instance.sync_version,
        "source_device": instance.source_device,
        "deleted_at": instance.deleted_at.isoformat() if instance.deleted_at else None,
        "payload": serialize_instance(instance),
    }


def reconcile_category_sync_id(old_sync_id, new_sync_id):
    from .models import SyncOutbox

    if str(old_sync_id) == str(new_sync_id):
        return

    retryable_statuses = [SyncOutbox.STATUS_PENDING, SyncOutbox.STATUS_FAILED]
    now = timezone.now()
    SyncOutbox.objects.filter(
        model_label="inventory.category",
        sync_id=old_sync_id,
        status__in=retryable_statuses,
    ).update(status=SyncOutbox.STATUS_SENT, sent_at=now, last_error="")

    product_outbox = SyncOutbox.objects.filter(
        model_label="inventory.product",
        status__in=retryable_statuses,
    )
    for item in product_outbox:
        envelope = item.payload if isinstance(item.payload, dict) else {}
        payload = envelope.get("payload")
        if isinstance(payload, dict) and str(payload.get("category")) == str(old_sync_id):
            payload["category"] = str(new_sync_id)
            item.payload = envelope
            item.save(update_fields=["payload"])


@transaction.atomic
def apply_cloud_record(record):
    from .models import SyncConflict

    model = get_sync_model(record["model"])
    sync_id = record["sync_id"]
    incoming_version = int(record.get("sync_version", 1))

    current = model.objects.filter(sync_id=sync_id).first()
    category_identity_match = False
    if current is None and model._meta.label_lower == "inventory.category":
        incoming_name = record.get("payload", {}).get("name")
        if isinstance(incoming_name, str) and incoming_name.strip():
            current = model.objects.filter(name__iexact=incoming_name).first()
            category_identity_match = current is not None

    if current:
        if not category_identity_match and current.sync_version > incoming_version:
            SyncConflict.objects.create(
                model_label=record["model"], sync_id=sync_id,
                local_version=current.sync_version, cloud_version=incoming_version,
                local_payload=serialize_instance(current), cloud_payload=record.get("payload", {}),
            )
            return {
                "status": "conflict",
                "sync_id": sync_id,
                "reason": "cloud_version_newer",
                "existing_version": current.sync_version,
                "incoming_version": incoming_version,
            }
        if (
            not category_identity_match
            and current.sync_version == incoming_version
            and current.source_device != record.get("source_device", "")
        ):
            if serialize_instance(current) != record.get("payload", {}):
                SyncConflict.objects.create(
                    model_label=record["model"], sync_id=sync_id,
                    local_version=current.sync_version, cloud_version=incoming_version,
                    local_payload=serialize_instance(current), cloud_payload=record.get("payload", {}),
                )
                return {
                    "status": "conflict",
                    "sync_id": sync_id,
                    "reason": "same_version_different_payload",
                    "existing_version": current.sync_version,
                    "incoming_version": incoming_version,
                }

    values = {}
    unresolved_foreign_keys = []
    for field in model._meta.concrete_fields:
        if field.primary_key or field.name in {"sync_updated_at", "sync_version", "deleted_at", "source_device", "sync_id"}:
            continue
        if field.name in {"created_by", "cancelled_by"}:
            continue
        if isinstance(field, ForeignKey):
            sync_id_value = record.get("payload", {}).get(field.name)
            if sync_id_value:
                try:
                    values[field.name] = field.remote_field.model.objects.get(sync_id=sync_id_value)
                except field.remote_field.model.DoesNotExist:
                    unresolved_foreign_keys.append(field.name)
            else:
                values[field.name] = None
            continue
        if field.name in record.get("payload", {}):
            raw = record["payload"][field.name]
            values[field.name] = field.to_python(raw) if raw is not None else None

    if unresolved_foreign_keys:
        return {"status": "pending", "sync_id": sync_id, "missing": unresolved_foreign_keys}

    deleted_at = record.get("deleted_at")
    if deleted_at:
        values["deleted_at"] = parse_datetime(deleted_at)
    else:
        values["deleted_at"] = None
    values["sync_version"] = (
        max(current.sync_version, incoming_version)
        if category_identity_match
        else incoming_version
    )
    values["source_device"] = record.get("source_device", "")

    if current:
        old_sync_id = current.sync_id
        for name, value in values.items():
            setattr(current, name, value)
        if category_identity_match:
            current.sync_id = sync_id
        current._sync_applying = True
        current.save()
        if category_identity_match:
            reconcile_category_sync_id(old_sync_id, sync_id)
    else:
        instance = model(sync_id=sync_id, **values)
        instance._sync_applying = True
        instance.save()
        auto_now_add_values = {
            field.attname: values[field.name]
            for field in model._meta.concrete_fields
            if getattr(field, "auto_now_add", False) and field.name in values
        }
        if auto_now_add_values:
            model.objects.filter(pk=instance.pk).update(**auto_now_add_values)
    return {"status": "accepted", "sync_id": sync_id}


def configured_device_id():
    return getattr(settings, "SYNC_DEVICE_ID", "").strip()
