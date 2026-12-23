from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.validators import validate_unique_phone

from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    phone = serializers.CharField(max_length=20)

    class Meta:
        model = Customer
        fields = ["id", "name", "phone", "address", "gstin", "current_due_balance", "created_at"]
        read_only_fields = ["current_due_balance", "created_at"]

    def validate_phone(self, value):
        try:
            return validate_unique_phone(Customer, value, self.instance, label="customer")
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages)

import datetime
import re
from decimal import Decimal

from django.db import IntegrityError, transaction
from .models import Bill, BillItem, Customer, Payment, PaymentAllocation, PaymentDirection
from apps.inventory.models import Product, StockMovement, MovementType, DocStatus


def get_next_bill_number(year=None):
    year = year or datetime.datetime.now().year
    prefix = f"INV-{year}-"
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    max_sequence = 0

    existing_numbers = (
        Bill.objects
        .filter(bill_number__startswith=prefix)
        .select_for_update()
        .values_list("bill_number", flat=True)
    )
    existing = set(existing_numbers)

    for bill_number in existing:
        match = pattern.match(bill_number)
        if match:
            max_sequence = max(max_sequence, int(match.group(1)))

    sequence = max_sequence + 1
    bill_number = f"{prefix}{sequence:04d}"
    while bill_number in existing:
        sequence += 1
        bill_number = f"{prefix}{sequence:04d}"
    return bill_number

class BillItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = BillItem
        fields = [
            "id", "product", "product_name", "unit_type", "quantity",
            "base_units_deducted", "selling_rate", "tax_rate", "tax_amount",
            "line_total"
        ]
        read_only_fields = ["base_units_deducted", "tax_amount", "line_total"]

class BillSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    customer_phone = serializers.CharField(source="customer.phone", read_only=True)
    customer_total_due = serializers.CharField(source="customer.current_due_balance", read_only=True)
    items = BillItemSerializer(many=True)

    # Adding payment mode support when a bill is paid during creation
    payment_mode = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Bill
        fields = [
            "id", "bill_number", "is_gst", "customer", "customer_name", "customer_phone", "customer_total_due",
            "subtotal", "tax_total", "grand_total", "paid_total", "due_total",
            "status", "public_token", "note", "items", "created_at", "payment_mode"
        ]
        read_only_fields = [
            "bill_number", "subtotal", "tax_total", "grand_total",
            "due_total", "status", "public_token", "created_at"
        ]

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("At least one item is required.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')

        # Validate stock availability for all line items before creating the bill
        for item_data in items_data:
            product = item_data['product']
            quantity = item_data['quantity']
            unit_type = item_data['unit_type']
            base_units_needed = product.to_base_units(quantity, unit_type)

            if product.current_stock_base_units < base_units_needed:
                raise serializers.ValidationError({
                    "items": f"'{product.name}' is out of stock or has insufficient quantity. Available: {product.stock_display()}, Requested: {quantity} {unit_type}."
                })

        # Calculate amounts
        subtotal = sum((item['quantity'] * item['selling_rate']) for item in items_data)
        tax_total = sum((item['quantity'] * item['selling_rate'] * item.get('tax_rate', 0) / 100) for item in items_data)
        grand_total = subtotal + tax_total

        paid_total = validated_data.get('paid_total', 0)
        due_total = grand_total - paid_total

        # Remove payment_mode explicitly before calling create on the Bill model
        payment_mode = validated_data.pop('payment_mode', 'CASH')

        # Allocate a year-based number and retry if a concurrent request claims it.
        bill = None
        bill_number = None
        for _ in range(100):
            bill_number = get_next_bill_number()
            try:
                with transaction.atomic():
                    bill = Bill.objects.create(
                        bill_number=bill_number,
                        subtotal=subtotal,
                        tax_total=tax_total,
                        grand_total=grand_total,
                        due_total=due_total,
                        created_by=self.context["request"].user,
                        **validated_data
                    )
                break
            except IntegrityError:
                if not Bill.objects.filter(bill_number=bill_number).exists():
                    raise

        if bill is None:
            raise serializers.ValidationError({
                "bill_number": "Could not allocate a unique bill number. Please retry."
            })

        # Update Customer balance
        customer = bill.customer

        # If paid at billing time, register a Payment and allocate it immediately
        if paid_total > 0:
            from .models import Payment, PaymentDirection, PaymentAllocation
            payment = Payment.objects.create(
                customer=customer,
                amount=paid_total,
                mode=payment_mode,
                direction=PaymentDirection.IN,
                note=f"Advance payment for {bill_number}",
                created_by=self.context["request"].user,
            )
            # Allocate to this specific bill
            PaymentAllocation.objects.create(
                payment=payment,
                bill=bill,
                allocated_amount=paid_total
            )

        customer.current_due_balance += due_total
        customer.save(update_fields=["current_due_balance"])

        # Create BillItems and deduct stock
        for item_data in items_data:
            product = item_data['product']
            quantity = item_data['quantity']
            unit_type = item_data['unit_type']
            selling_rate = item_data['selling_rate']
            tax_rate = item_data.get('tax_rate', 0)

            line_total = quantity * selling_rate
            tax_amount = line_total * tax_rate / 100
            line_total_with_tax = line_total + tax_amount

            base_units_deducted = product.to_base_units(quantity, unit_type)

            BillItem.objects.create(
                bill=bill,
                product=product,
                unit_type=unit_type,
                quantity=quantity,
                base_units_deducted=base_units_deducted,
                selling_rate=selling_rate,
                tax_rate=tax_rate,
                tax_amount=tax_amount,
                line_total=line_total_with_tax,
                cost_snapshot_wac=product.current_wac
            )

            # Stock Deduction
            old_qty = product.current_stock_base_units
            product.current_stock_base_units = old_qty - base_units_deducted
            product.save(update_fields=["current_stock_base_units"])

            # Record Stock Movement
            StockMovement.objects.create(
                product=product,
                movement_type=MovementType.SALE,
                quantity_base_units=-base_units_deducted,  # Negative for sales
                reference_id=f"BILL:{bill.pk}",
                note=bill.note,
                created_by=self.context["request"].user,
            )

        return bill

class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id", "customer", "amount", "mode", "direction", "note", "created_by", "created_at"
        ]
        read_only_fields = ["id", "created_by", "created_at"]

    @transaction.atomic
    def create(self, validated_data):
        request = self.context.get("request")
        if request and hasattr(request, "user"):
            validated_data["created_by"] = request.user

        payment = super().create(validated_data)

        if payment.direction == PaymentDirection.IN:
            remaining_amount = payment.amount
            customer = payment.customer

            unpaid_bills = Bill.objects.filter(
                customer=customer,
                status=DocStatus.ACTIVE,
                due_total__gt=0
            ).order_by("created_at")

            for bill in unpaid_bills:
                if remaining_amount <= 0:
                    break

                allocate = min(remaining_amount, bill.due_total)
                PaymentAllocation.objects.create(
                    payment=payment,
                    bill=bill,
                    allocated_amount=allocate
                )

                bill.paid_total += allocate
                bill.due_total -= allocate
                bill.save(update_fields=["paid_total", "due_total"])

                remaining_amount -= allocate

            customer.current_due_balance -= payment.amount
            customer.save(update_fields=["current_due_balance"])

        return payment

from .models import SalesReturn, SalesReturnItem, SettlementMode, ReturnCondition

class SalesReturnItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = SalesReturnItem
        fields = ["id", "product", "product_name", "condition", "unit_type", "quantity", "base_units", "rate", "line_total"]
        read_only_fields = ["base_units", "line_total"]

class SalesReturnSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    bill_number = serializers.CharField(source="bill.bill_number", read_only=True)
    items = SalesReturnItemSerializer(many=True)

    class Meta:
        model = SalesReturn
        fields = ["id", "customer", "customer_name", "bill", "bill_number", "settlement_mode", "total_amount", "note", "items", "created_at"]
        read_only_fields = ["total_amount", "created_at"]

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("At least one item is required.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop('items')

        # Calculate amount
        total_amount = sum((item['quantity'] * item['rate']) for item in items_data)

        sales_return = SalesReturn.objects.create(
            total_amount=total_amount,
            created_by=self.context["request"].user,
            **validated_data
        )

        customer = sales_return.customer

        # Settle the return value
        if sales_return.settlement_mode == SettlementMode.DUE_ADJUSTMENT:
            customer.current_due_balance -= total_amount
            customer.save(update_fields=["current_due_balance"])

        for item_data in items_data:
            product = item_data['product']
            quantity = item_data['quantity']
            unit_type = item_data['unit_type']
            condition = item_data['condition']
            rate = item_data['rate']

            line_total = quantity * rate
            base_units = product.to_base_units(quantity, unit_type)

            SalesReturnItem.objects.create(
                sales_return=sales_return,
                product=product,
                condition=condition,
                unit_type=unit_type,
                quantity=quantity,
                base_units=base_units,
                rate=rate,
                line_total=line_total
            )

            # If sellable, put back in stock
            if condition == ReturnCondition.SELLABLE:
                product.current_stock_base_units += base_units
                product.save(update_fields=["current_stock_base_units"])

                StockMovement.objects.create(
                    product=product,
                    movement_type=MovementType.RETURN_SELLABLE,
                    quantity_base_units=base_units,
                    reference_id=f"RETURN:{sales_return.pk}",
                    note=sales_return.note,
                    created_by=self.context["request"].user,
                )
            else:
                StockMovement.objects.create(
                    product=product,
                    movement_type=MovementType.RETURN_DAMAGED,
                    quantity_base_units=0,  # Damaged, doesn't add to sellable stock
                    reference_id=f"RETURN:{sales_return.pk}",
                    note=sales_return.note,
                    created_by=self.context["request"].user,
                )

        return sales_return

    @transaction.atomic
    def update(self, instance, validated_data):
        instance = SalesReturn.objects.select_for_update().select_related("customer").get(pk=instance.pk)
        items_data = validated_data.pop("items", None)

        old_customer = instance.customer
        new_customer = validated_data.get("customer", old_customer)
        old_settlement = instance.settlement_mode
        new_settlement = validated_data.get("settlement_mode", old_settlement)

        if items_data is None:
            total_amount = instance.total_amount
            prepared_items = None
        else:
            total_amount = sum((item["quantity"] * item["rate"]) for item in items_data)
            prepared_items = []

        old_items = list(instance.items.select_related("product"))

        if old_settlement == SettlementMode.DUE_ADJUSTMENT:
            old_customer.current_due_balance += instance.total_amount
            old_customer.save(update_fields=["current_due_balance"])

        if prepared_items is not None:
            old_sellable = {}
            for old_item in old_items:
                if old_item.condition == ReturnCondition.SELLABLE:
                    old_sellable[old_item.product_id] = (
                        old_sellable.get(old_item.product_id, Decimal("0")) + old_item.base_units
                    )

            product_ids = set(old_sellable)
            product_ids.update(item["product"].pk for item in items_data)
            products = Product.objects.select_for_update().filter(pk__in=product_ids).order_by("pk")
            products_by_id = {product.pk: product for product in products}

            new_sellable = {}
            for item_data in items_data:
                product = products_by_id[item_data["product"].pk]
                base_units = product.to_base_units(item_data["quantity"], item_data["unit_type"])
                prepared_item = {
                    "product": product,
                    "condition": item_data["condition"],
                    "unit_type": item_data["unit_type"],
                    "quantity": item_data["quantity"],
                    "base_units": base_units,
                    "rate": item_data["rate"],
                    "line_total": item_data["quantity"] * item_data["rate"],
                }
                prepared_items.append(prepared_item)
                if item_data["condition"] == ReturnCondition.SELLABLE:
                    new_sellable[product.pk] = (
                        new_sellable.get(product.pk, Decimal("0")) + base_units
                    )

            for product_id, product in products_by_id.items():
                old_quantity = old_sellable.get(product_id, Decimal("0"))
                new_quantity = new_sellable.get(product_id, Decimal("0"))
                final_quantity = product.current_stock_base_units - old_quantity + new_quantity
                if final_quantity < 0:
                    raise serializers.ValidationError({
                        "items": f"'{product.name}' does not have enough stock to apply this edit."
                    })
                product.current_stock_base_units = final_quantity
                product.save(update_fields=["current_stock_base_units"])

            for old_item in old_items:
                if old_item.condition == ReturnCondition.SELLABLE:
                    StockMovement.objects.create(
                        product=products_by_id[old_item.product_id],
                        movement_type=MovementType.CANCEL_RESTORE,
                        quantity_base_units=-old_item.base_units,
                        reference_id=f"RETURN:{instance.pk}",
                        note="Sales return edit reversal",
                        created_by=self.context["request"].user,
                    )

            for old_item in old_items:
                old_item.delete()

            instance._prefetched_objects_cache = {}

        if new_settlement == SettlementMode.DUE_ADJUSTMENT:
            locked_customers = Customer.objects.select_for_update().filter(
                pk__in={old_customer.pk, new_customer.pk}
            )
            customers_by_id = {customer.pk: customer for customer in locked_customers}
            customer = customers_by_id[new_customer.pk]
            customer.current_due_balance -= total_amount
            customer.save(update_fields=["current_due_balance"])
        elif old_customer.pk != new_customer.pk:
            # No customer balance effect for cash/UPI refunds unless the old record used due adjustment.
            locked_customers = Customer.objects.select_for_update().filter(
                pk__in={old_customer.pk, new_customer.pk}
            )
            customers_by_id = {customer.pk: customer for customer in locked_customers}

        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.total_amount = total_amount
        instance.save()

        if prepared_items is not None:
            for item_data in prepared_items:
                SalesReturnItem.objects.create(sales_return=instance, **item_data)
                if item_data["condition"] == ReturnCondition.SELLABLE:
                    StockMovement.objects.create(
                        product=item_data["product"],
                        movement_type=MovementType.RETURN_SELLABLE,
                        quantity_base_units=item_data["base_units"],
                        reference_id=f"RETURN:{instance.pk}",
                        note=instance.note,
                        created_by=self.context["request"].user,
                    )
                else:
                    StockMovement.objects.create(
                        product=item_data["product"],
                        movement_type=MovementType.RETURN_DAMAGED,
                        quantity_base_units=0,
                        reference_id=f"RETURN:{instance.pk}",
                        note=instance.note,
                        created_by=self.context["request"].user,
                    )

        return instance
