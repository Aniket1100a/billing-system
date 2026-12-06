import uuid

from django.db import migrations, models


def populate_sync_ids(apps, schema_editor):
    for app_label in ("accounts", "inventory", "billing"):
        app = apps.get_app_config(app_label)
        for model in app.get_models():
            if not any(field.name == "sync_id" for field in model._meta.concrete_fields):
                continue
            seen = set()
            for instance in model.objects.all().iterator():
                if instance.sync_id is None or instance.sync_id in seen:
                    instance.sync_id = uuid.uuid4()
                    instance.save(update_fields=["sync_id"])
                seen.add(instance.sync_id)


class Migration(migrations.Migration):
    dependencies = [
        ("sync", "0001_initial"),
        ("accounts", "0002_shopsettings_deleted_at_shopsettings_source_device_and_more"),
        ("billing", "0003_bill_deleted_at_bill_source_device_bill_sync_id_and_more"),
        ("inventory", "0006_category_deleted_at_category_source_device_and_more"),
    ]

    operations = [
        migrations.RunPython(populate_sync_ids, migrations.RunPython.noop),
    ]
