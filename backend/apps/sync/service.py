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


@transaction.atomic
def apply_cloud_record(record):
    from .models import SyncConflict

    model = get_sync_model(record["model"])
    sync_id = record["sync_id"]
    incoming_version = int(record.get("sync_version", 1))

    current = model.objects.filter(sync_id=sync_id).first()
    if current:
        if current.sync_version > incoming_version:
            SyncConflict.objects.create(
                model_label=record["model"], sync_id=sync_id,
                local_version=current.sync_version, cloud_version=incoming_version,
                local_payload=serialize_instance(current), cloud_payload=record.get("payload", {}),
            )
            return {"status": "conflict", "sync_id": sync_id}
        if current.sync_version == incoming_version and current.source_device != record.get("source_device", ""):
            if serialize_instance(current) != record.get("payload", {}):
                SyncConflict.objects.create(
                    model_label=record["model"], sync_id=sync_id,
                    local_version=current.sync_version, cloud_version=incoming_version,
                    local_payload=serialize_instance(current), cloud_payload=record.get("payload", {}),
                )
                return {"status": "conflict", "sync_id": sync_id}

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
    values["sync_version"] = incoming_version
    values["source_device"] = record.get("source_device", "")

    if current:
        for name, value in values.items():
            setattr(current, name, value)
        current._sync_applying = True
        current.save()
    else:
        instance = model(sync_id=sync_id, **values)
        instance._sync_applying = True
        instance.save()
    return {"status": "accepted", "sync_id": sync_id}


def configured_device_id():
    return getattr(settings, "SYNC_DEVICE_ID", "").strip()
