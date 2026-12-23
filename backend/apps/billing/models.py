import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from apps.accounts.validators import normalize_phone, validate_phone
from apps.inventory.models import MONEY, QTY, UNIT_COST, ZERO, DocStatus, Product, UnitType
from apps.sync.models import SyncMixin


class Customer(SyncMixin, models.Model):
    name = models.CharField(max_length=200)                                   # required
    phone = models.CharField(max_length=10, unique=True, validators=[validate_phone])  # required
    address = models.TextField()                                               # required
    gstin = models.CharField(max_length=15, blank=True, default="")
    current_due_balance = models.DecimalField(default=ZERO, **MONEY)           # what the customer owes us
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["name"])]

    def __str__(self) -> str:
        return f"{self.name} ({self.phone})"

    def clean(self):
        super().clean()
        if self.phone:
            self.phone = normalize_phone(self.phone)

    def save(self, *args, **kwargs):
        if self.phone:
            self.phone = normalize_phone(self.phone)
        super().save(*args, **kwargs)


class Bill(SyncMixin, models.Model):
    bill_number = models.CharField(max_length=30, unique=True)
    is_gst = models.BooleanField(default=False)
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="bills")  # required
    subtotal = models.DecimalField(default=ZERO, **MONEY)
    tax_total = models.DecimalField(default=ZERO, **MONEY)
    grand_total = models.DecimalField(default=ZERO, **MONEY)
    paid_total = models.DecimalField(default=ZERO, **MONEY)
    due_total = models.DecimalField(default=ZERO, **MONEY)
    status = models.CharField(max_length=10, choices=DocStatus.choices, default=DocStatus.ACTIVE)
    public_token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    note = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                     on_delete=models.SET_NULL, related_name="+")
    cancel_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["customer", "created_at"]),
            models.Index(fields=["status", "created_at"]),
        ]

    def __str__(self) -> str:
        return self.bill_number


class BillItem(SyncMixin, models.Model):
    bill = models.ForeignKey(Bill, on_delete=models.PROTECT, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="bill_items")
    unit_type = models.CharField(max_length=10, choices=UnitType.choices, default=UnitType.BASE)
    quantity = models.DecimalField(validators=[MinValueValidator(Decimal("0.001"))], **QTY)
    base_units_deducted = models.DecimalField(**QTY)
    selling_rate = models.DecimalField(validators=[MinValueValidator(ZERO)], **MONEY)  # per entered unit
    tax_rate = models.DecimalField(max_digits=5, decimal_places=2, default=ZERO)
    tax_amount = models.DecimalField(default=ZERO, **MONEY)
    line_total = models.DecimalField(**MONEY)
    # Frozen cost per base unit at the moment of sale. OWNER-ONLY: never serialised
    # on billing APIs, PDFs or WhatsApp text.
    cost_snapshot_wac = models.DecimalField(default=ZERO, **UNIT_COST)

    class Meta:
        indexes = [models.Index(fields=["product"])]

    def __str__(self) -> str:
        return f"{self.bill_id}: {self.quantity} x {self.product_id}"


class PaymentMode(models.TextChoices):
    CASH = "CASH", "Cash"
    UPI = "UPI", "UPI"
    BANK = "BANK", "Bank"


class PaymentDirection(models.TextChoices):
    IN = "IN", "Received from customer"
    OUT = "OUT", "Refunded to customer"


class Payment(SyncMixin, models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(validators=[MinValueValidator(Decimal("0.01"))], **MONEY)
    mode = models.CharField(max_length=5, choices=PaymentMode.choices)
    direction = models.CharField(max_length=3, choices=PaymentDirection.choices, default=PaymentDirection.IN)
    note = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["customer", "-created_at"]), models.Index(fields=["mode", "created_at"])]

    def __str__(self) -> str:
        return f"{self.direction} {self.amount} {self.mode}"


class PaymentAllocation(SyncMixin, models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="allocations")
    bill = models.ForeignKey(Bill, on_delete=models.PROTECT, related_name="allocations")
    allocated_amount = models.DecimalField(validators=[MinValueValidator(Decimal("0.01"))], **MONEY)

    class Meta:
        indexes = [models.Index(fields=["bill"])]


class SettlementMode(models.TextChoices):
    DUE_ADJUSTMENT = "DUE_ADJUSTMENT", "Reduce customer's due"
    CASH_REFUND = "CASH_REFUND", "Cash refund"
    UPI_REFUND = "UPI_REFUND", "UPI refund"


class SalesReturn(SyncMixin, models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="returns")
    bill = models.ForeignKey(Bill, null=True, blank=True, on_delete=models.PROTECT, related_name="returns")
    settlement_mode = models.CharField(max_length=20, choices=SettlementMode.choices)
    total_amount = models.DecimalField(default=ZERO, **MONEY)
    note = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class ReturnCondition(models.TextChoices):
    SELLABLE = "SELLABLE", "Sellable (goes back to stock)"
    DAMAGED = "DAMAGED", "Damaged (not restocked)"


class SalesReturnItem(SyncMixin, models.Model):
    sales_return = models.ForeignKey(SalesReturn, on_delete=models.PROTECT, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="return_items")
    condition = models.CharField(max_length=10, choices=ReturnCondition.choices)
    unit_type = models.CharField(max_length=10, choices=UnitType.choices, default=UnitType.BASE)
    quantity = models.DecimalField(validators=[MinValueValidator(Decimal("0.001"))], **QTY)
    base_units = models.DecimalField(**QTY)
    rate = models.DecimalField(validators=[MinValueValidator(ZERO)], **MONEY)
    line_total = models.DecimalField(**MONEY)
