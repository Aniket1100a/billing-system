from decimal import Decimal

from rest_framework.test import APITestCase

from apps.accounts.models import User

from .models import Category, MovementType, Product, Purchase, StockMovement, Supplier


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

    def make_purchase(self, product_id, **extra):
        supplier = Supplier.objects.create(name="Supplier A", phone="9876543210", address="Pune")
        data = {
            "supplier": supplier.id,
            "supplier_bill_no": "SUP-001",
            "purchase_date": "2026-01-02",
            "paid_amount": "5.00",
            "note": "Initial stock",
            "items": [{
                "product": product_id,
                "unit_type": "BASE",
                "quantity": "10",
                "buying_price": "5.00",
            }],
        }
        data.update(extra)
        response = self.client.post("/api/inventory/purchases/", data, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data, supplier

    def test_purchase_can_be_edited_and_adjusts_stock_and_supplier_due(self):
        product_id = self.make_product().data["id"]
        purchase_data, supplier = self.make_purchase(product_id)
        purchase_id = purchase_data["id"]

        response = self.client.put(
            f"/api/inventory/purchases/{purchase_id}/",
            {
                "supplier": supplier.id,
                "supplier_bill_no": "SUP-002",
                "purchase_date": "2026-01-03",
                "paid_amount": "10.00",
                "note": "Corrected bill",
                "items": [{
                    "product": product_id,
                    "unit_type": "BASE",
                    "quantity": "8",
                    "buying_price": "6.00",
                }],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200, response.data)
        purchase = Purchase.objects.get(pk=purchase_id)
        product = Product.objects.get(pk=product_id)
        supplier.refresh_from_db()
        self.assertEqual(purchase.supplier_bill_no, "SUP-002")
        self.assertEqual(purchase.total_amount, Decimal("48.00"))
        self.assertEqual(purchase.paid_amount, Decimal("10.00"))
        self.assertEqual(purchase.due_amount, Decimal("38.00"))
        self.assertEqual(product.current_stock_base_units, Decimal("8"))
        self.assertEqual(supplier.current_due_balance, Decimal("38.00"))
        self.assertEqual(purchase.items.count(), 1)
        self.assertEqual(response.data["items"][0]["quantity"], "8.000")
        self.assertEqual(
            list(StockMovement.objects.filter(reference_id=f"PURCHASE:{purchase_id}").order_by("id").values_list(
                "movement_type", "quantity_base_units"
            )),
            [
                (MovementType.PURCHASE, Decimal("10.000")),
                (MovementType.CANCEL_RESTORE, Decimal("-10.000")),
                (MovementType.PURCHASE, Decimal("8.000")),
            ],
        )

    def test_purchase_edit_cannot_make_stock_negative(self):
        product_id = self.make_product().data["id"]
        purchase_data, supplier = self.make_purchase(product_id)
        product = Product.objects.get(pk=product_id)
        Product.objects.filter(pk=product_id).update(current_stock_base_units=Decimal("2"))

        response = self.client.put(
            f"/api/inventory/purchases/{purchase_data['id']}/",
            {
                "supplier": supplier.id,
                "supplier_bill_no": "SUP-001",
                "purchase_date": "2026-01-02",
                "paid_amount": "5.00",
                "note": "Initial stock",
                "items": [{
                    "product": product_id,
                    "unit_type": "BASE",
                    "quantity": "1",
                    "buying_price": "5.00",
                }],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        product.refresh_from_db()
        self.assertEqual(product.current_stock_base_units, Decimal("2"))
        self.assertEqual(Purchase.objects.get(pk=purchase_data["id"]).total_amount, Decimal("50.00"))
        self.assertEqual(StockMovement.objects.filter(
            reference_id=f"PURCHASE:{purchase_data['id']}"
        ).count(), 1)

    def test_purchase_paid_amount_cannot_be_less_than_allocated_supplier_payments(self):
        product_id = self.make_product().data["id"]
        purchase_data, supplier = self.make_purchase(product_id)
        Purchase.objects.filter(pk=purchase_data["id"]).update(paid_amount=Decimal("20.00"))
        from .models import SupplierPayment, SupplierPaymentAllocation
        from apps.billing.models import PaymentMode

        payment = SupplierPayment.objects.create(
            supplier=supplier,
            amount=Decimal("15.00"),
            mode=PaymentMode.CASH,
        )
        SupplierPaymentAllocation.objects.create(
            payment=payment,
            purchase_id=purchase_data["id"],
            allocated_amount=Decimal("15.00"),
        )

        response = self.client.patch(
            f"/api/inventory/purchases/{purchase_data['id']}/",
            {"paid_amount": "10.00"},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Purchase.objects.get(pk=purchase_data["id"]).paid_amount, Decimal("20.00"))
