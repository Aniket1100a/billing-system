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

from django.db import transaction
from django.db.models import Max
from .models import Bill, BillItem, Payment, PaymentAllocation, PaymentDirection
from apps.inventory.models import Product, StockMovement, MovementType, DocStatus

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

        # Generate Bill Number — format: INV-YYYY-NNNN
        # Use the DB primary-key sequence (MAX id + 1) so we're never tripped up
        # by any legacy / corrupted bill_number strings in the database.
        year = datetime.datetime.now().year
        max_id = Bill.objects.aggregate(max_id=Max('id'))['max_id'] or 0
        seq = max_id + 1          # next sequential number (1-based)
        bill_number = f"INV-{year}-{seq:04d}"

        # Remove payment_mode explicitly before calling create on the Bill model
        payment_mode = validated_data.pop('payment_mode', 'CASH')

        # Create Bill
        bill = Bill.objects.create(
            bill_number=bill_number,
            subtotal=subtotal,
            tax_total=tax_total,
            grand_total=grand_total,
            due_total=due_total,
            created_by=self.context["request"].user,
            **validated_data
        )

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
