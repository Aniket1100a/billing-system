import uuid

from django.db import models
from django.utils import timezone


class SyncMixin(models.Model):
    sync_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    sync_version = models.PositiveIntegerField(default=1)
    sync_updated_at = models.DateTimeField(auto_now=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    source_device = models.CharField(max_length=100, blank=True, default="")

    class Meta:
        abstract = True

    def soft_delete(self, using=None, device=""):
        self.deleted_at = timezone.now()
        self.sync_version += 1
        self.source_device = device
        self.save(using=using, update_fields=["deleted_at", "sync_version", "source_device", "sync_updated_at"])


class SyncOutbox(models.Model):
    STATUS_PENDING = "PENDING"
    STATUS_SENT = "SENT"
    STATUS_FAILED = "FAILED"
    STATUS_CONFLICT = "CONFLICT"

    model_label = models.CharField(max_length=100)
    sync_id = models.UUIDField(db_index=True)
    payload = models.JSONField()
    sync_version = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, default=STATUS_PENDING)
    attempts = models.PositiveIntegerField(default=0)
    last_error = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["created_at", "id"]
        indexes = [models.Index(fields=["status", "created_at"])]


class SyncDevice(models.Model):
    device_id = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=150, blank=True, default="")
    last_pushed_at = models.DateTimeField(null=True, blank=True)
    last_pulled_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)


class SyncConflict(models.Model):
    model_label = models.CharField(max_length=100)
    sync_id = models.UUIDField(db_index=True)
    local_version = models.PositiveIntegerField()
    cloud_version = models.PositiveIntegerField()
    local_payload = models.JSONField()
    cloud_payload = models.JSONField()
    resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
