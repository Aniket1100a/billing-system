from decimal import Decimal
import datetime

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Max, Sum
from rest_framework import serializers

from apps.accounts.validators import validate_unique_phone

from .models import Category, MovementType, Product, StockMovement, Supplier, Purchase, PurchaseItem, SupplierPayment, SupplierPaymentAllocation, DocStatus


def _as_drf_error(exc: DjangoValidationError):
    return serializers.ValidationError(exc.messages)


class CategorySerializer(serializers.ModelSerializer):
    product_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ["id", "name", "product_count"]

    def validate_name(self, value):
        value = value.strip()
        qs = Category.objects.filter(name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A category with this name already exists.")
        return value


class ProductSerializer(serializers.ModelSerializer):
    """Safe for the billing/staff screens: it NEVER exposes purchase cost or WAC.

    `opening_cost_per_base_unit` is write-only (used once when adding a product
    with opening stock) and is never returned.
    """

    category_name = serializers.CharField(source="category.name", read_only=True)
    stock_display = serializers.SerializerMethodField()
    is_low_stock = serializers.BooleanField(read_only=True)

    opening_stock_base_units = serializers.DecimalField(
        max_digits=12, decimal_places=3, write_only=True, required=False, min_value=Decimal("0")
    )
    opening_cost_per_base_unit = serializers.DecimalField(
        max_digits=12, decimal_places=4, write_only=True, required=False, min_value=Decimal("0")
    )

    class Meta:
        model = Product
        fields = [
            "id", "name", "category", "category_name", "hsn_code", "gst_rate",
            "base_unit", "sub_pack_unit", "sub_conversion_factor", "pack_unit", "conversion_factor",
            "current_stock_base_units", "stock_display",
            "min_stock_threshold", "is_low_stock", "is_active",
            "opening_stock_base_units", "opening_cost_per_base_unit",
        ]
        read_only_fields = ["current_stock_base_units"]

    def get_stock_display(self, obj) -> str:
        return obj.stock_display()

    def validate_name(self, value):
        value = value.strip()
        qs = Product.objects.filter(name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A product with this name already exists.")
        return value

    def validate(self, attrs):
        # Merge with the existing values so partial updates are validated too.
        inst = self.instance
        sub_pack_unit = attrs.get("sub_pack_unit", inst.sub_pack_unit if inst else None) or None
        sub_factor = attrs.get("sub_conversion_factor", inst.sub_conversion_factor if inst else Decimal("1"))
        pack_unit = attrs.get("pack_unit", inst.pack_unit if inst else None) or None
        factor = attrs.get("conversion_factor", inst.conversion_factor if inst else Decimal("1"))
        base_unit = attrs.get("base_unit", inst.base_unit if inst else "Piece")

        if sub_pack_unit:
            if sub_factor is None or sub_factor <= 0:
                raise serializers.ValidationError({"sub_conversion_factor": "Sub-pack size must be greater than zero."})
            if sub_pack_unit.strip().lower() == base_unit.strip().lower():
                raise serializers.ValidationError({"sub_pack_unit": "Sub-pack unit must be different from the base unit."})
        else:
            attrs["sub_pack_unit"] = None
            attrs["sub_conversion_factor"] = Decimal("1")

        if pack_unit:
            if factor is None or factor <= 0:
                raise serializers.ValidationError({"conversion_factor": "Pack size must be greater than zero."})
            if pack_unit.strip().lower() == base_unit.strip().lower():
                raise serializers.ValidationError({"pack_unit": "Pack unit must be different from the base unit."})
        else:
            attrs["pack_unit"] = None
            attrs["conversion_factor"] = Decimal("1")

        if attrs.get("opening_cost_per_base_unit") is not None and not attrs.get("opening_stock_base_units"):
            attrs.pop("opening_cost_per_base_unit")
        if inst and ("opening_stock_base_units" in attrs or "opening_cost_per_base_unit" in attrs):
            raise serializers.ValidationError(
                "Opening stock can only be set when adding a product. Use Stock Adjustment later."
            )
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        opening_qty = validated_data.pop("opening_stock_base_units", Decimal("0")) or Decimal("0")
        opening_cost = validated_data.pop("opening_cost_per_base_unit", Decimal("0")) or Decimal("0")

        product = Product(**validated_data)
        if opening_qty > 0:
            product.current_stock_base_units = opening_qty
            product.current_wac = opening_cost
        product.save()

        if opening_qty > 0:
            StockMovement.objects.create(
                product=product,
                movement_type=MovementType.ADJUSTMENT,
                quantity_base_units=opening_qty,
                reference_id=f"PRODUCT:{product.pk}",
                note="Opening stock",
                created_by=self.context["request"].user,
            )
        return product


class SupplierSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(max_length=20)

    class Meta:
        model = Supplier
        fields = ["id", "name", "phone", "address", "gstin", "current_due_balance", "created_at"]
        read_only_fields = ["current_due_balance", "created_at"]

    def validate_phone(self, value):
        try:
            return validate_unique_phone(Supplier, value, self.instance, label="supplier")
        except DjangoValidationError as exc:
            raise _as_drf_error(exc)

class PurchaseItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = PurchaseItem
        fields = [
            "id", "product", "product_name", "unit_type", "quantity",
            "base_units_added", "buying_price", "cost_per_base_unit", "line_total"
        ]
        read_only_fields = ["base_units_added", "cost_per_base_unit", "line_total"]

class PurchaseSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    items = PurchaseItemSerializer(many=True)
    allocated_amount = serializers.SerializerMethodField()

    class Meta:
        model = Purchase
        fields = [
            "id", "supplier", "supplier_name", "supplier_bill_no", "purchase_date",
            "total_amount", "paid_amount", "due_amount", "status", "note",
            "items", "allocated_amount", "created_at"
        ]
        read_only_fields = ["total_amount", "due_amount", "status", "created_at"]

    def get_allocated_amount(self, obj):
        return obj.allocations.aggregate(total=Sum("allocated_amount"))["total"] or Decimal("0.00")

    def validate_paid_amount(self, value):
        if value < 0:
            raise serializers.ValidationError("Paid amount cannot be negative.")
        return value

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("At least one item is required.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')

        # Calculate amounts
        total_amount = sum((item['quantity'] * item['buying_price']) for item in items_data)
        paid_amount = validated_data.get('paid_amount', Decimal('0'))
        if paid_amount > total_amount:
            raise serializers.ValidationError({"paid_amount": "Paid amount cannot exceed the purchase total."})
        due_amount = total_amount - paid_amount

        # If supplier_bill_no is missing, auto-generate one — format: PUR-YYYY-NNNN
        # Use MAX(id) so we're never tripped up by any corrupted old bill numbers.
        if not validated_data.get('supplier_bill_no'):
            year = datetime.datetime.now().year
            max_id = Purchase.objects.aggregate(max_id=Max('id'))['max_id'] or 0
            seq = max_id + 1
            validated_data['supplier_bill_no'] = f"PUR-{year}-{seq:04d}"

        # Create Purchase
        purchase = Purchase.objects.create(
            total_amount=total_amount,
            due_amount=due_amount,
            created_by=self.context["request"].user,
            **validated_data
        )

        # Update Supplier balance
        supplier = purchase.supplier
        supplier.current_due_balance += due_amount
        supplier.save(update_fields=["current_due_balance"])

        # Create PurchaseItems and update stock + WAC
        for item_data in items_data:
            product = item_data['product']
            quantity = item_data['quantity']
            unit_type = item_data['unit_type']
            buying_price = item_data['buying_price']

            line_total = quantity * buying_price
            base_units_added = product.to_base_units(quantity, unit_type)
            if unit_type == "SUB_PACK":
                cost_per_base_unit = buying_price / product.sub_conversion_factor
            elif unit_type == "PACK":
                cost_per_base_unit = buying_price / product.conversion_factor
            else:
                cost_per_base_unit = buying_price

            PurchaseItem.objects.create(
                purchase=purchase,
                product=product,
                unit_type=unit_type,
                quantity=quantity,
                base_units_added=base_units_added,
                buying_price=buying_price,
                cost_per_base_unit=cost_per_base_unit,
                line_total=line_total
            )

            # WAC Calculation
            old_qty = product.current_stock_base_units
            old_wac = product.current_wac

            new_qty = old_qty + base_units_added
            if new_qty > 0:
                new_wac = ((old_qty * old_wac) + (base_units_added * cost_per_base_unit)) / new_qty
            else:
                new_wac = old_wac

            product.current_stock_base_units = new_qty
            product.current_wac = new_wac
            product.save(update_fields=["current_stock_base_units", "current_wac"])

            # Record Stock Movement
            StockMovement.objects.create(
                product=product,
                movement_type=MovementType.PURCHASE,
                quantity_base_units=base_units_added,
                reference_id=f"PURCHASE:{purchase.pk}",
                note=purchase.note,
                created_by=self.context["request"].user,
            )

        return purchase

    @transaction.atomic
    def update(self, instance, validated_data):
        instance = Purchase.objects.select_for_update().get(pk=instance.pk)
        if instance.status != DocStatus.ACTIVE:
            raise serializers.ValidationError("Cancelled purchases cannot be edited.")

        items_data = validated_data.pop("items", None)
        new_supplier = validated_data.get("supplier", instance.supplier)
        allocated_amount = instance.allocations.aggregate(
            total=Sum("allocated_amount")
        )["total"] or Decimal("0.00")
        if new_supplier.pk != instance.supplier_id and allocated_amount > 0:
            raise serializers.ValidationError({
                "supplier": "The supplier cannot be changed after payments have been allocated."
            })

        paid_amount = validated_data.get("paid_amount", instance.paid_amount)
        if paid_amount < allocated_amount:
            raise serializers.ValidationError({
                "paid_amount": "Paid amount cannot be less than payments already allocated to this purchase."
            })

        if items_data is None:
            total_amount = instance.total_amount
            prepared_items = None
        else:
            total_amount = sum((item["quantity"] * item["buying_price"]) for item in items_data)
            prepared_items = []

        if paid_amount > total_amount:
            raise serializers.ValidationError({"paid_amount": "Paid amount cannot exceed the purchase total."})
        due_amount = total_amount - paid_amount

        old_items = list(instance.items.select_related("product"))
        if prepared_items is not None:
            product_ids = {item.product_id for item in old_items}
            product_ids.update(item["product"].pk for item in items_data)
            products = Product.objects.select_for_update().filter(pk__in=product_ids).order_by("pk")
            products_by_id = {product.pk: product for product in products}

            old_quantities = {}
            for old_item in old_items:
                old_quantities[old_item.product_id] = (
                    old_quantities.get(old_item.product_id, Decimal("0")) + old_item.base_units_added
                )

            new_quantities = {}
            for item_data in items_data:
                product = products_by_id[item_data["product"].pk]
                quantity = item_data["quantity"]
                unit_type = item_data["unit_type"]
                buying_price = item_data["buying_price"]
                base_units_added = product.to_base_units(quantity, unit_type)
                if unit_type == "SUB_PACK":
                    cost_per_base_unit = buying_price / product.sub_conversion_factor
                elif unit_type == "PACK":
                    cost_per_base_unit = buying_price / product.conversion_factor
                else:
                    cost_per_base_unit = buying_price

                prepared_items.append({
                    "product": product,
                    "unit_type": unit_type,
                    "quantity": quantity,
                    "buying_price": buying_price,
                    "base_units_added": base_units_added,
                    "cost_per_base_unit": cost_per_base_unit,
                    "line_total": quantity * buying_price,
                })
                new_quantities[product.pk] = (
                    new_quantities.get(product.pk, Decimal("0")) + base_units_added
                )

            for product_id, product in products_by_id.items():
                old_quantity = old_quantities.get(product_id, Decimal("0"))
                new_quantity = new_quantities.get(product_id, Decimal("0"))
                final_quantity = product.current_stock_base_units - old_quantity + new_quantity
                if final_quantity < 0:
                    raise serializers.ValidationError({
                        "items": (
                            f"'{product.name}' does not have enough stock to apply this edit. "
                            f"Available stock: {product.stock_display()}."
                        )
                    })

                # Reverse the old receipt value before averaging the replacement lines.
                remaining_quantity = max(product.current_stock_base_units - old_quantity, Decimal("0"))
                product.current_stock_base_units = remaining_quantity
                for item_data in prepared_items:
                    if item_data["product"].pk != product_id:
                        continue
                    added_quantity = item_data["base_units_added"]
                    if added_quantity > 0:
                        new_quantity_for_wac = product.current_stock_base_units + added_quantity
                        product.current_wac = (
                            product.current_stock_base_units * product.current_wac
                            + added_quantity * item_data["cost_per_base_unit"]
                        ) / new_quantity_for_wac
                        product.current_stock_base_units = new_quantity_for_wac

                product.current_stock_base_units = final_quantity
                product.save(update_fields=["current_stock_base_units", "current_wac"])

            for old_item in old_items:
                StockMovement.objects.create(
                    product=products_by_id[old_item.product_id],
                    movement_type=MovementType.CANCEL_RESTORE,
                    quantity_base_units=-old_item.base_units_added,
                    reference_id=f"PURCHASE:{instance.pk}",
                    note="Purchase edit reversal",
                    created_by=self.context["request"].user,
                )

            for old_item in old_items:
                old_item.delete()

            instance._prefetched_objects_cache = {}

        old_supplier = instance.supplier
        supplier_ids = {old_supplier.pk, new_supplier.pk}
        locked_suppliers = Supplier.objects.select_for_update().filter(pk__in=supplier_ids)
        suppliers_by_id = {supplier.pk: supplier for supplier in locked_suppliers}
        old_supplier = suppliers_by_id[old_supplier.pk]
        new_supplier = suppliers_by_id[new_supplier.pk]

        old_supplier.current_due_balance -= instance.due_amount
        old_supplier.save(update_fields=["current_due_balance"])

        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.total_amount = total_amount
        instance.paid_amount = paid_amount
        instance.due_amount = due_amount
        instance.save()

        new_supplier.current_due_balance += due_amount
        new_supplier.save(update_fields=["current_due_balance"])

        if prepared_items is not None:
            for item_data in prepared_items:
                product = item_data["product"]
                PurchaseItem.objects.create(purchase=instance, **item_data)
                StockMovement.objects.create(
                    product=product,
                    movement_type=MovementType.PURCHASE,
                    quantity_base_units=item_data["base_units_added"],
                    reference_id=f"PURCHASE:{instance.pk}",
                    note=instance.note,
                    created_by=self.context["request"].user,
                )

        return instance

class SupplierPaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierPayment
        fields = ["id", "supplier", "amount", "mode", "note", "created_at", "created_by"]
        read_only_fields = ["id", "created_by", "created_at"]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError("Amount must be greater than zero.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        request = self.context.get("request")
        if request and hasattr(request, "user"):
            validated_data["created_by"] = request.user

        payment = super().create(validated_data)
        remaining_amount = payment.amount
        supplier = payment.supplier

        # FIFO logic to allocate payment against oldest active due purchases
        unpaid_purchases = Purchase.objects.filter(
            supplier=supplier,
            status=DocStatus.ACTIVE,
            due_amount__gt=0
        ).order_by("purchase_date", "id")

        for purch in unpaid_purchases:
            if remaining_amount <= 0:
                break

            allocate = min(remaining_amount, purch.due_amount)
            SupplierPaymentAllocation.objects.create(
                payment=payment,
                purchase=purch,
                allocated_amount=allocate
            )

            purch.paid_amount += allocate
            purch.due_amount -= allocate
            purch.save(update_fields=["paid_amount", "due_amount"])

            remaining_amount -= allocate

        # Subtract from the total due balance
        supplier.current_due_balance -= payment.amount
        supplier.save(update_fields=["current_due_balance"])

        return payment
