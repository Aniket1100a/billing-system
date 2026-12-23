from rest_framework.test import APITestCase

from apps.accounts.models import User

from .models import Customer, Bill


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


class BillPdfTests(APITestCase):
    def setUp(self):
        self.customer = Customer.objects.create(name="PDF Customer", phone="9876543210", address="Test Address")
        self.bill = Bill.objects.create(
            bill_number="INV-2026-0001",
            customer=self.customer,
            subtotal=100,
            tax_total=0,
            grand_total=100,
            paid_total=100,
            due_total=0,
        )

    def test_next_bill_number_is_based_on_invoice_sequence(self):
        Bill.objects.create(
            bill_number="INV-2026-0002",
            customer=self.customer,
            grand_total=50,
        )

        from .serializers import get_next_bill_number

        self.assertEqual(get_next_bill_number(year=2026), "INV-2026-0003")

    def test_public_pdf_is_accessible_with_public_token(self):
        self.client.logout()
        res = self.client.get(f"/api/billing/public-bills/{self.bill.public_token}/pdf/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/pdf")
        self.assertTrue(res.content.startswith(b"%PDF-"))

    def test_bill_pdf_action_requires_login(self):
        res = self.client.get(f"/api/billing/bills/{self.bill.id}/pdf/")
        self.assertEqual(res.status_code, 401)

    def test_authenticated_bill_pdf_action_returns_pdf(self):
        user = User.objects.create_user("pdf-owner", password="Passw0rd!x", role="OWNER")
        self.client.force_authenticate(user)
        res = self.client.get(f"/api/billing/bills/{self.bill.id}/pdf/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/pdf")
        self.assertEqual(res["Content-Disposition"], f'attachment; filename="{self.bill.bill_number}.pdf"')
        self.assertTrue(res.content.startswith(b"%PDF-"))

    def test_bill_pdf_handles_gst_and_special_xml_characters(self):
        from apps.accounts.models import ShopSettings
        from apps.inventory.models import Category, Product, UnitType

        shop = ShopSettings.load()
        shop.shop_name = "Ram & Sons <Hardware>"
        shop.address = "Line 1 & 2\nCity"
        shop.gstin = "27AABCU9603R1ZM"
        shop.save()

        cat = Category.objects.create(name="Tools")
        prod = Product.objects.create(
            name="Cutter & Blade <Pro>",
            category=cat,
            hsn_code="8203",
            base_unit="Piece",
            pack_unit="Box",
            conversion_factor=10,
            current_stock_base_units=50,
        )
        customer = Customer.objects.create(
            name="A & B Traders",
            phone="9876543211",
            address="Plot <5> & Main Rd",
            gstin="27AAAAA0000A1Z5",
        )
        gst_bill = Bill.objects.create(
            bill_number="INV-2026-0002",
            is_gst=True,
            customer=customer,
            subtotal=100,
            tax_total=18,
            grand_total=118,
            paid_total=100,
            due_total=18,
            note="Terms & Conditions <GST>",
        )
        from .models import BillItem
        BillItem.objects.create(
            bill=gst_bill,
            product=prod,
            unit_type=UnitType.BASE,
            quantity=2,
            base_units_deducted=2,
            selling_rate=50,
            tax_rate=18,
            tax_amount=18,
            line_total=118,
        )
        user = User.objects.create_user("pdf-owner-2", password="Passw0rd!x", role="OWNER")
        self.client.force_authenticate(user)
        res = self.client.get(f"/api/billing/bills/{gst_bill.id}/pdf/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/pdf")
        self.assertTrue(res.content.startswith(b"%PDF-"))
