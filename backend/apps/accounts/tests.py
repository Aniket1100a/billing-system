from django.test import override_settings
from rest_framework.test import APITestCase

from .models import User


def make_user(username, role, password="Passw0rd!x"):
    return User.objects.create_user(username=username, password=password, role=role)


class AuthTests(APITestCase):
    def setUp(self):
        self.owner = make_user("owner", "OWNER")
        self.staff = make_user("staff", "STAFF")

    def login(self, username, password="Passw0rd!x"):
        return self.client.post("/api/auth/login/", {"username": username, "password": password}, format="json")

    def auth(self, username):
        res = self.login(username)
        self.assertEqual(res.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")

    def test_api_requires_login(self):
        for url in ["/api/inventory/products/", "/api/billing/customers/", "/api/auth/me/"]:
            self.assertEqual(self.client.get(url).status_code, 401, url)

    def test_login_success_and_role(self):
        res = self.login("owner")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["user"]["role"], "OWNER")

    def test_login_lockout_after_repeated_failures(self):
        with override_settings(MAX_FAILED_LOGINS=3):
            for _ in range(3):
                self.assertEqual(self.login("staff", "wrong").status_code, 401)
            # Locked now: even the right password is refused.
            self.assertEqual(self.login("staff").status_code, 429)
        # Unknown user gets the same generic message, no hint that it doesn't exist.
        res = self.login("nobody", "x")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.data["detail"], "Wrong username or password.")

    def test_pin_flow_and_reports_gate(self):
        self.auth("owner")
        # Reports closed without PIN token
        self.assertEqual(self.client.get("/api/reports/status/").status_code, 403)
        # Can't verify before a PIN exists
        self.assertEqual(self.client.post("/api/auth/owner-pin/verify/", {"pin": "1234"}).status_code, 400)
        # Set PIN needs the password
        bad = self.client.post("/api/auth/owner-pin/set/", {"password": "nope", "new_pin": "4821"})
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post("/api/auth/owner-pin/set/", {"password": "Passw0rd!x", "new_pin": "4821"})
        self.assertEqual(ok.status_code, 200)
        self.owner.refresh_from_db()
        self.assertNotIn("4821", self.owner.owner_pin_hash)  # stored hashed

        self.assertEqual(self.client.post("/api/auth/owner-pin/verify/", {"pin": "0000"}).status_code, 401)
        good = self.client.post("/api/auth/owner-pin/verify/", {"pin": "4821"})
        self.assertEqual(good.status_code, 200)
        token = good.data["pin_token"]
        res = self.client.get("/api/reports/status/", HTTP_X_OWNER_PIN_TOKEN=token)
        self.assertEqual(res.status_code, 200)

        # Changing the PIN kills the old unlock token.
        self.client.post("/api/auth/owner-pin/set/",
                         {"password": "Passw0rd!x", "current_pin": "4821", "new_pin": "9753"})
        res = self.client.get("/api/reports/status/", HTTP_X_OWNER_PIN_TOKEN=token)
        self.assertEqual(res.status_code, 403)

    def test_pin_must_be_4_to_6_digits(self):
        self.auth("owner")
        for bad in ["123", "1234567", "12ab"]:
            res = self.client.post("/api/auth/owner-pin/set/", {"password": "Passw0rd!x", "new_pin": bad})
            self.assertEqual(res.status_code, 400, bad)

    def test_pin_lockout(self):
        self.auth("owner")
        self.owner.set_owner_pin("4821")
        with override_settings(MAX_FAILED_PINS=3):
            for _ in range(3):
                self.client.post("/api/auth/owner-pin/verify/", {"pin": "0000"})
            res = self.client.post("/api/auth/owner-pin/verify/", {"pin": "4821"})
        self.assertEqual(res.status_code, 429)

    def test_staff_can_never_open_reports_or_pin(self):
        self.auth("staff")
        self.assertEqual(self.client.post("/api/auth/owner-pin/verify/", {"pin": "1234"}).status_code, 403)
        self.assertEqual(self.client.post("/api/auth/owner-pin/set/",
                                          {"password": "Passw0rd!x", "new_pin": "1234"}).status_code, 403)
        self.assertEqual(self.client.get("/api/reports/status/").status_code, 403)

    def test_staff_cannot_reuse_a_forged_token(self):
        self.auth("staff")
        res = self.client.get("/api/reports/status/", HTTP_X_OWNER_PIN_TOKEN="forged")
        self.assertEqual(res.status_code, 403)


class DataBackupTests(APITestCase):
    def setUp(self):
        self.owner = make_user("owner", "OWNER")
        self.staff = make_user("staff", "STAFF")

    def auth(self, username):
        res = self.client.post("/api/auth/login/", {"username": username, "password": "Passw0rd!x"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")

    def test_staff_cannot_export_or_import_data(self):
        self.auth("staff")
        self.assertEqual(self.client.get("/api/auth/export-data/").status_code, 403)
        self.assertEqual(self.client.post("/api/auth/import-data/", {"password": "Passw0rd!x", "backup": {}}, format="json").status_code, 403)

    def test_owner_can_export_and_restore_backup(self):
        from apps.billing.models import Customer

        self.auth("owner")
        customer = Customer.objects.create(name="Backup Customer", phone="9876543210", address="Backup Address")

        exported = self.client.get("/api/auth/export-data/")
        self.assertEqual(exported.status_code, 200)
        backup = exported.json()
        self.assertEqual(backup["format"], "shop-billing-backup")
        self.assertGreaterEqual(backup["record_count"], 1)

        customer.delete()
        self.assertFalse(Customer.objects.filter(name="Backup Customer").exists())

        restored = self.client.post("/api/auth/import-data/", {
            "password": "Passw0rd!x",
            "backup": backup,
        }, format="json")
        self.assertEqual(restored.status_code, 200, restored.data)
        self.assertTrue(Customer.objects.filter(name="Backup Customer", phone="9876543210").exists())

    def test_import_requires_correct_password(self):
        self.auth("owner")
        exported = self.client.get("/api/auth/export-data/")
        backup = exported.json()

        response = self.client.post("/api/auth/import-data/", {
            "password": "wrong-password",
            "backup": backup,
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_import_rejects_invalid_format(self):
        self.auth("owner")
        response = self.client.post("/api/auth/import-data/", {
            "password": "Passw0rd!x",
            "backup": {"format": "other-format", "version": 1, "records": []},
        }, format="json")
        self.assertEqual(response.status_code, 400)
