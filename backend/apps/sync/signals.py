from django.conf import settings
from django.db.models.signals import post_save, pre_delete, pre_save
from django.dispatch import receiver
from django.utils import timezone

from .models import SyncMixin, SyncOutbox
from .service import sync_payload


@receiver(post_save)
def enqueue_sync_save(sender, instance, created, **kwargs):
    if not isinstance(instance, SyncMixin):
        return
    if getattr(instance, "_sync_applying", False):
        return
    if sender._meta.proxy:
        return

    record = sync_payload(instance)
    SyncOutbox.objects.create(
        model_label=record["model"],
        sync_id=instance.sync_id,
        sync_version=instance.sync_version,
        payload=record,
        status=SyncOutbox.STATUS_PENDING,
    )


@receiver(pre_delete)
def enqueue_sync_delete(sender, instance, **kwargs):
    if not isinstance(instance, SyncMixin):
        return
    if getattr(instance, "_sync_applying", False):
        return
    record = sync_payload(instance)
    record["deleted_at"] = timezone.now().isoformat()
    SyncOutbox.objects.create(
        model_label=record["model"],
        sync_id=instance.sync_id,
        sync_version=instance.sync_version + 1,
        payload=record,
        status=SyncOutbox.STATUS_PENDING,
    )


@receiver(pre_save)
def increment_sync_version(sender, instance, **kwargs):
    if not isinstance(instance, SyncMixin):
        return
    if getattr(instance, "_sync_applying", False):
        return
    if getattr(instance, "pk", None):
        instance.sync_version = int(instance.sync_version or 1) + 1
    instance.source_device = getattr(settings, "SYNC_DEVICE_ID", "")
