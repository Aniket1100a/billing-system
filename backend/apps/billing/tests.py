from rest_framework.test import APITestCase

from apps.accounts.models import User

from .models import Customer


class CustomerApiTests(APITestCase):
    def setUp(self):
        self.client.force_authenticate(User.objects.create_user("s", password="Passw0rd!x", role="STAFF"))

    def test_customer_requires_name_phone_address(self):
        res = self.client.post("/api/billing/customers/", {"gstin": "x"}, format="json")
        self.assertEqual(res.status_code, 400)
        for field in ("name", "phone", "address"):
            self.assertIn(field, res.data)

    def test_customer_create_unique_phone_and_readonly_due(self):
        ok = self.client.post("/api/billing/customers/",
                              {"name": "Ramesh Patil", "phone": "98765 43210", "address": "Village X",
                               "current_due_balance": "5000"}, format="json")
        self.assertEqual(ok.status_code, 201, ok.data)
        self.assertEqual(ok.data["phone"], "9876543210")
        self.assertEqual(Customer.objects.get().current_due_balance, 0)  # cannot be set by hand
        dup = self.client.post("/api/billing/customers/",
                               {"name": "Someone Else", "phone": "+919876543210", "address": "Y"},
                               format="json")
        self.assertEqual(dup.status_code, 400)

    def test_customer_cannot_be_deleted(self):
        c = Customer.objects.create(name="A", phone="9123456789", address="X")
        self.assertEqual(self.client.delete(f"/api/billing/customers/{c.id}/").status_code, 405)

    def test_dues_filter_sorted_highest_first(self):
        Customer.objects.create(name="A", phone="9123456781", address="X", current_due_balance=100)
        Customer.objects.create(name="B", phone="9123456782", address="X", current_due_balance=900)
        Customer.objects.create(name="C", phone="9123456783", address="X", current_due_balance=0)
        res = self.client.get("/api/billing/customers/?with_dues=1")
        self.assertEqual([c["name"] for c in res.data["results"]], ["B", "A"])
