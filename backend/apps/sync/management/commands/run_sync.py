from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.sync.client import pull_changes, push_pending


class Command(BaseCommand):
    help = "Push local changes and pull cloud changes"

    def handle(self, *args, **options):
        device_id = getattr(settings, "SYNC_DEVICE_ID", "")
        if not device_id:
            raise CommandError("SYNC_DEVICE_ID is not configured")
        if not getattr(settings, "SYNC_CLOUD_URL", ""):
            raise CommandError("SYNC_CLOUD_URL is not configured")
        if not getattr(settings, "SYNC_CLOUD_TOKEN", ""):
            raise CommandError("SYNC_CLOUD_TOKEN is not configured")

        try:
            push_result = push_pending(device_id)
            pull_result = pull_changes(device_id)
            from apps.sync.models import SyncDevice
            device, _ = SyncDevice.objects.get_or_create(device_id=device_id)
            device.last_error = ""
            device.save(update_fields=["last_error"])
            self.stdout.write(self.style.SUCCESS(
                f"Push: {push_result}; Pull: {pull_result}"
            ))
        except Exception as exc:
            from apps.sync.models import SyncDevice
            device, _ = SyncDevice.objects.get_or_create(device_id=device_id)
            device.last_error = str(exc)
            device.save(update_fields=["last_error"])
            raise CommandError(str(exc)) from exc
