import uuid
from datetime import datetime, timezone as datetime_timezone
from unittest.mock import patch

from django.test import override_settings
from rest_framework.test import APITestCase

from apps.billing.models import Bill, Customer
from .client import push_pending
from .models import SyncOutbox
from .service import apply_cloud_record
from apps.inventory.models import Category


class SyncRejectionTests(APITestCase):
    def test_newly_synced_bill_keeps_incoming_created_at(self):
        customer = Customer.objects.create(
            name="Sync test customer",
            phone="9999999999",
            address="Test address",
        )
        bill_created_at = datetime(2026, 12, 17, 8, 30, tzinfo=datetime_timezone.utc)
        bill_sync_id = uuid.uuid4()

        result = apply_cloud_record({
            "model": "billing.bill",
            "sync_id": str(bill_sync_id),
            "sync_version": 1,
            "source_device": "cloud-device",
            "payload": {
                "bill_number": "SYNC-TEST-1",
                "is_gst": False,
                "customer": str(customer.sync_id),
                "created_at": bill_created_at.isoformat(),
            },
        })

        bill = Bill.objects.get(sync_id=bill_sync_id)
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(bill.created_at, bill_created_at)

    def test_same_name_category_adopts_incoming_sync_id_and_relinks_outbox(self):
        category = Category.objects.create(name="Tape")
        old_sync_id = category.sync_id
        new_sync_id = uuid.uuid4()
        category_outbox = SyncOutbox.objects.create(
            model_label="inventory.category",
            sync_id=old_sync_id,
            payload={"model": "inventory.category", "payload": {"name": "Tape"}},
            status=SyncOutbox.STATUS_FAILED,
        )
        product_outbox = SyncOutbox.objects.create(
            model_label="inventory.product",
            sync_id=uuid.uuid4(),
            payload={
                "model": "inventory.product",
                "payload": {"name": "Tape roll", "category": str(old_sync_id)},
            },
            status=SyncOutbox.STATUS_FAILED,
        )

        result = apply_cloud_record({
            "model": "inventory.category",
            "sync_id": str(new_sync_id),
            "sync_version": 1,
            "source_device": "cloud-device",
            "payload": {"name": "Tape"},
        })

        category.refresh_from_db()
        category_outbox.refresh_from_db()
        product_outbox.refresh_from_db()
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(category.sync_id, new_sync_id)
        self.assertEqual(Category.objects.filter(name__iexact="Tape").count(), 1)
        self.assertEqual(category_outbox.status, SyncOutbox.STATUS_SENT)
        self.assertEqual(
            product_outbox.payload["payload"]["category"],
            str(new_sync_id),
        )

    @override_settings(SYNC_CLOUD_TOKEN="test-token")
    def test_push_response_preserves_conflict_versions(self):
        sync_id = str(uuid.uuid4())
        with patch(
            "apps.sync.service.apply_cloud_record",
            return_value={
                "status": "conflict",
                "sync_id": sync_id,
                "reason": "cloud_version_newer",
                "existing_version": 3,
                "incoming_version": 2,
            },
        ):
            response = self.client.post(
                "/api/sync/push/",
                {
                    "device_id": "test-device",
                    "records": [{"sync_id": sync_id, "model": "inventory.supplier"}],
                },
                format="json",
                HTTP_X_SYNC_TOKEN="test-token",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["rejected"],
            [{
                "sync_id": sync_id,
                "status": "conflict",
                "reason": "cloud_version_newer",
                "existing_version": 3,
                "incoming_version": 2,
            }],
        )

    @override_settings(SYNC_CLOUD_TOKEN="test-token")
    def test_push_response_preserves_missing_related_records(self):
        sync_id = str(uuid.uuid4())
        with patch(
            "apps.sync.service.apply_cloud_record",
            return_value={"status": "pending", "sync_id": sync_id, "missing": ["category"]},
        ):
            response = self.client.post(
                "/api/sync/push/",
                {
                    "device_id": "test-device",
                    "records": [{"sync_id": sync_id, "model": "inventory.product"}],
                },
                format="json",
                HTTP_X_SYNC_TOKEN="test-token",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data["rejected"],
            [{"sync_id": sync_id, "status": "pending", "missing": ["category"]}],
        )

    @patch("apps.sync.client.post_json")
    def test_push_pending_saves_specific_rejection_reason(self, post_json):
        item = SyncOutbox.objects.create(
            model_label="inventory.product",
            sync_id=uuid.uuid4(),
            payload={"payload": {"name": "Test"}},
            sync_version=1,
        )
        post_json.return_value = {
            "accepted": [],
            "rejected": [{
                "sync_id": str(item.sync_id),
                "status": "pending",
                "missing": ["category"],
            }],
        }

        push_pending("test-device")

        item.refresh_from_db()
        self.assertEqual(item.status, SyncOutbox.STATUS_FAILED)
        self.assertEqual(item.last_error, "Cloud is waiting for related records: category")

    @patch("apps.sync.client.post_json")
    def test_push_pending_saves_conflict_versions(self, post_json):
        item = SyncOutbox.objects.create(
            model_label="inventory.supplier",
            sync_id=uuid.uuid4(),
            payload={"payload": {"name": "Supplier"}},
            sync_version=2,
        )
        post_json.return_value = {
            "accepted": [],
            "rejected": [{
                "sync_id": str(item.sync_id),
                "status": "conflict",
                "reason": "cloud_version_newer",
                "existing_version": 3,
                "incoming_version": 2,
            }],
        }

        push_pending("test-device")

        item.refresh_from_db()
        self.assertEqual(
            item.last_error,
            "Conflict: cloud version 3 vs device version 2 (cloud_version_newer)",
        )
