from decimal import Decimal

from rest_framework.test import APITestCase

from apps.accounts.models import User

from .models import Category, Product, StockMovement, Supplier


class InventoryApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user("staff", password="Passw0rd!x", role="STAFF")
        self.client.force_authenticate(self.user)
        self.cat = Category.objects.create(name="Boxes")

    def make_product(self, **extra):
        data = {"name": "5 Ply Box 12x10", "category": self.cat.id, "base_unit": "Piece",
                "pack_unit": "Bundle", "conversion_factor": "72",
                "default_selling_price": "18.50", "min_stock_threshold": "50"}
        data.update(extra)
        return self.client.post("/api/inventory/products/", data, format="json")

    # ---- products ----
    def test_create_product_with_opening_stock_and_no_cost_leak(self):
        res = self.make_product(opening_stock_base_units="360", opening_cost_per_base_unit="12.5")
        self.assertEqual(res.status_code, 201, res.data)
        for secret in ("current_wac", "opening_cost_per_base_unit", "cost", "wac", "profit"):
            self.assertNotIn(secret, res.data)
        self.assertEqual(Decimal(res.data["current_stock_base_units"]), Decimal("360"))
        self.assertEqual(res.data["stock_display"], "5 Bundle + 0 Piece")

        product = Product.objects.get()
        self.assertEqual(product.current_wac, Decimal("12.5"))
        move = StockMovement.objects.get()
        self.assertEqual(move.movement_type, "ADJUSTMENT")
        self.assertEqual(move.quantity_base_units, Decimal("360"))

        # List / detail / low-stock never expose cost either
        for url in ["/api/inventory/products/", f"/api/inventory/products/{product.id}/",
                    "/api/inventory/products/low-stock/"]:
            body = self.client.get(url).content.decode()
            self.assertNotIn("wac", body.lower(), url)
            self.assertNotIn("opening_cost", body, url)

    def test_stock_cannot_be_edited_directly(self):
        pid = self.make_product().data["id"]
        res = self.client.patch(f"/api/inventory/products/{pid}/",
                                {"current_stock_base_units": "9999"}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(Product.objects.get(pk=pid).current_stock_base_units, Decimal("0"))

    def test_product_name_unique_case_insensitive(self):
        self.assertEqual(self.make_product().status_code, 201)
        res = self.make_product(name="5 ply box 12X10")
        self.assertEqual(res.status_code, 400)
        self.assertIn("name", res.data)

    def test_pack_unit_rules(self):
        res = self.make_product(pack_unit="Piece")  # same as base
        self.assertEqual(res.status_code, 400)
        res = self.make_product(name="Tape", pack_unit="Box", conversion_factor="0")
        self.assertEqual(res.status_code, 400)
        # No pack unit -> factor reset to 1
        res = self.make_product(name="Cutter", pack_unit=None, conversion_factor="12")
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(Decimal(res.data["conversion_factor"]), Decimal("1"))

    def test_to_base_units_conversion(self):
        p = Product.objects.create(name="Tape", category=self.cat, pack_unit="Box", conversion_factor=Decimal("72"))
        self.assertEqual(p.to_base_units(5, "PACK"), Decimal("360"))
        self.assertEqual(p.to_base_units(10, "BASE"), Decimal("10"))

    def test_opening_stock_not_allowed_on_update(self):
        pid = self.make_product().data["id"]
        res = self.client.patch(f"/api/inventory/products/{pid}/",
                                {"opening_stock_base_units": "5"}, format="json")
        self.assertEqual(res.status_code, 400)

    def test_low_stock_list_and_auto_clear(self):
        pid = self.make_product(opening_stock_base_units="40", opening_cost_per_base_unit="10").data["id"]
        low = self.client.get("/api/inventory/products/low-stock/")
        self.assertEqual([p["id"] for p in low.data], [pid])  # 40 <= 50
        Product.objects.filter(pk=pid).update(current_stock_base_units=Decimal("200"))
        self.assertEqual(self.client.get("/api/inventory/products/low-stock/").data, [])

    def test_products_cannot_be_deleted_only_hidden(self):
        pid = self.make_product().data["id"]
        self.assertEqual(self.client.delete(f"/api/inventory/products/{pid}/").status_code, 405)
        self.client.patch(f"/api/inventory/products/{pid}/", {"is_active": False}, format="json")
        self.assertEqual(self.client.get("/api/inventory/products/").data["count"], 0)
        self.assertEqual(self.client.get("/api/inventory/products/?include_inactive=1").data["count"], 1)

    def test_category_with_products_cannot_be_deleted(self):
        self.make_product()
        res = self.client.delete(f"/api/inventory/categories/{self.cat.id}/")
        self.assertEqual(res.status_code, 400)
        self.assertIn("cannot be deleted", res.data["detail"])

    # ---- suppliers ----
    def test_supplier_requires_name_phone_address(self):
        res = self.client.post("/api/inventory/suppliers/", {}, format="json")
        self.assertEqual(res.status_code, 400)
        for field in ("name", "phone", "address"):
            self.assertIn(field, res.data)

    def test_supplier_phone_validated_normalised_unique(self):
        bad = self.client.post("/api/inventory/suppliers/",
                               {"name": "A", "phone": "12345", "address": "X"}, format="json")
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post("/api/inventory/suppliers/",
                              {"name": "ABC Packaging", "phone": "+91 98765-43210", "address": "Pune"},
                              format="json")
        self.assertEqual(ok.status_code, 201, ok.data)
        self.assertEqual(ok.data["phone"], "9876543210")
        dup = self.client.post("/api/inventory/suppliers/",
                               {"name": "Other", "phone": "9876543210", "address": "Y"}, format="json")
        self.assertEqual(dup.status_code, 400)
        self.assertEqual(Supplier.objects.count(), 1)
