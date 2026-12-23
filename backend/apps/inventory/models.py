from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import F
from django.db.models.functions import Lower

from apps.accounts.validators import normalize_phone, validate_phone
from apps.sync.models import SyncMixin

# Money -> 2 decimals. Quantities -> 3 decimals.
# Cost *per base unit* (WAC) uses 4 decimals so cheap items (e.g. Rs 16.6667 per
# piece from a Rs 1200 bundle of 72) don't lose precision and distort profit.
MONEY = dict(max_digits=12, decimal_places=2)
QTY = dict(max_digits=12, decimal_places=3)
UNIT_COST = dict(max_digits=12, decimal_places=4)

ZERO = Decimal("0")


def fmt_qty(value: Decimal) -> str:
    """12.000 -> '12', 2.500 -> '2.5' (no trailing zeros, never scientific)."""
    text = format(Decimal(value), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


class UnitType(models.TextChoices):
    BASE = "BASE", "Base unit"
    SUB_PACK = "SUB_PACK", "Sub-pack unit"
    PACK = "PACK", "Pack unit"


class Category(SyncMixin, models.Model):
    name = models.CharField(max_length=100)

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]
        constraints = [models.UniqueConstraint(Lower("name"), name="uniq_category_name_ci")]

    def __str__(self) -> str:
        return self.name


class ProductQuerySet(models.QuerySet):
    def low_stock(self):
        return self.filter(is_active=True, current_stock_base_units__lte=F("min_stock_threshold"))


class Product(SyncMixin, models.Model):
    name = models.CharField(max_length=200)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    hsn_code = models.CharField(max_length=10, blank=True, default="")
    gst_rate = models.DecimalField(max_digits=5, decimal_places=2, default=ZERO,
                                   validators=[MinValueValidator(ZERO)])

    # Everything is stored in the smallest (base) unit, e.g. "Piece".
    base_unit = models.CharField(max_length=30, default="Piece")
    sub_pack_unit = models.CharField(max_length=30, null=True, blank=True)   # e.g. "Roll"
    sub_conversion_factor = models.DecimalField(
        default=Decimal("1"), validators=[MinValueValidator(Decimal("0.001"))], **QTY
    )  # 1 sub_pack = sub_conversion_factor base units
    pack_unit = models.CharField(max_length=30, null=True, blank=True)   # e.g. "Bundle", "Box"
    conversion_factor = models.DecimalField(
        default=Decimal("1"), validators=[MinValueValidator(Decimal("0.001"))], **QTY
    )  # 1 pack = conversion_factor base units

    # Owner-only data: never serialised on billing/staff APIs.
    current_wac = models.DecimalField(default=ZERO, **UNIT_COST)

    current_stock_base_units = models.DecimalField(default=ZERO, **QTY)
    min_stock_threshold = models.DecimalField(default=ZERO, validators=[MinValueValidator(ZERO)], **QTY)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        ordering = ["name"]
        constraints = [models.UniqueConstraint(Lower("name"), name="uniq_product_name_ci")]
        indexes = [models.Index(fields=["is_active", "name"])]

    def __str__(self) -> str:
        return self.name

    def clean(self):
        super().clean()
        if self.sub_pack_unit:
            if self.sub_conversion_factor is None or self.sub_conversion_factor <= 0:
                raise ValidationError({"sub_conversion_factor": "Sub-pack size must be greater than zero."})
            if self.sub_pack_unit.strip().lower() == (self.base_unit or "").strip().lower():
                raise ValidationError({"sub_pack_unit": "Sub-pack unit must be different from the base unit."})
        else:
            self.sub_conversion_factor = Decimal("1")

        if self.pack_unit:
            if self.conversion_factor is None or self.conversion_factor <= 0:
                raise ValidationError({"conversion_factor": "Pack size must be greater than zero."})
            if self.pack_unit.strip().lower() == (self.base_unit or "").strip().lower():
                raise ValidationError({"pack_unit": "Pack unit must be different from the base unit."})
        else:
            # No pack unit -> factor is meaningless; keep it at 1.
            self.conversion_factor = Decimal("1")

    @property
    def is_low_stock(self) -> bool:
        return self.is_active and self.current_stock_base_units <= self.min_stock_threshold

    def to_base_units(self, quantity, unit_type: str) -> Decimal:
        quantity = Decimal(quantity)
        if unit_type == UnitType.SUB_PACK:
            if not self.sub_pack_unit:
                raise ValidationError(f"{self.name} has no sub-pack unit.")
            return quantity * self.sub_conversion_factor
        if unit_type == UnitType.PACK:
            if not self.pack_unit:
                raise ValidationError(f"{self.name} has no pack unit.")
            return quantity * self.conversion_factor
        return quantity

    def stock_display(self) -> str:
        """Human text like '2 Box + 3 Roll + 4 Piece' for non-technical users."""
        stock = self.current_stock_base_units
        if stock <= 0:
            return f"0 {self.base_unit}"

        parts = []
        rem = stock

        if self.pack_unit and self.conversion_factor > 1:
            packs, rem = divmod(rem, self.conversion_factor)
            if packs > 0:
                parts.append(f"{fmt_qty(packs)} {self.pack_unit}")

        if self.sub_pack_unit and self.sub_conversion_factor > 1:
            sub_packs, rem = divmod(rem, self.sub_conversion_factor)
            if sub_packs > 0:
                parts.append(f"{fmt_qty(sub_packs)} {self.sub_pack_unit}")

        if rem > 0:
            parts.append(f"{fmt_qty(rem)} {self.base_unit}")
        elif not parts:
            parts.append(f"0 {self.base_unit}")
        else:
            parts.append(f"0 {self.base_unit}")

        return " + ".join(parts)


class MovementType(models.TextChoices):
    PURCHASE = "PURCHASE", "Purchase"
    SALE = "SALE", "Sale"
    RETURN_SELLABLE = "RETURN_SELLABLE", "Return (sellable)"
    RETURN_DAMAGED = "RETURN_DAMAGED", "Return (damaged)"
    CANCEL_RESTORE = "CANCEL_RESTORE", "Cancelled bill/purchase reversal"
    ADJUSTMENT = "ADJUSTMENT", "Stock adjustment"


class StockMovement(SyncMixin, models.Model):
    """Append-only log of every stock change. Never edited, never deleted."""

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="movements")
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    quantity_base_units = models.DecimalField(**QTY)  # signed: + in, - out
    reference_id = models.CharField(max_length=50, blank=True, default="")  # e.g. "BILL:12"
    note = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["product", "-created_at"])]

    def __str__(self) -> str:
        return f"{self.movement_type} {self.quantity_base_units} x {self.product_id}"


class Supplier(SyncMixin, models.Model):
    name = models.CharField(max_length=200)                      # required
    phone = models.CharField(max_length=10, unique=True, validators=[validate_phone])  # required
    address = models.TextField()                                  # required
    gstin = models.CharField(max_length=15, blank=True, default="")
    current_due_balance = models.DecimalField(default=ZERO, **MONEY)  # what WE owe the supplier
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def clean(self):
        super().clean()
        if self.phone:
            self.phone = normalize_phone(self.phone)

    def save(self, *args, **kwargs):
        if self.phone:
            self.phone = normalize_phone(self.phone)
        super().save(*args, **kwargs)


class DocStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    CANCELLED = "CANCELLED", "Cancelled"


class Purchase(SyncMixin, models.Model):
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchases")  # required
    supplier_bill_no = models.CharField(max_length=50, blank=True, default="")
    purchase_date = models.DateField()
    total_amount = models.DecimalField(default=ZERO, **MONEY)
    paid_amount = models.DecimalField(default=ZERO, **MONEY)
    due_amount = models.DecimalField(default=ZERO, **MONEY)
    status = models.CharField(max_length=10, choices=DocStatus.choices, default=DocStatus.ACTIVE)
    note = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True,
                                     on_delete=models.SET_NULL, related_name="+")
    cancel_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-purchase_date", "-id"]
        indexes = [models.Index(fields=["supplier", "-purchase_date"]), models.Index(fields=["status"])]

    def __str__(self) -> str:
        return f"Purchase #{self.pk} - {self.supplier}"


class PurchaseItem(SyncMixin, models.Model):
    purchase = models.ForeignKey(Purchase, on_delete=models.PROTECT, related_name="items")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="purchase_items")
    unit_type = models.CharField(max_length=10, choices=UnitType.choices, default=UnitType.BASE)
    quantity = models.DecimalField(validators=[MinValueValidator(Decimal("0.001"))], **QTY)
    base_units_added = models.DecimalField(**QTY)           # quantity * conversion if PACK
    buying_price = models.DecimalField(validators=[MinValueValidator(ZERO)], **MONEY)  # per entered unit
    cost_per_base_unit = models.DecimalField(**UNIT_COST)   # buying_price / conversion
    line_total = models.DecimalField(**MONEY)

    def __str__(self) -> str:
        return f"{self.quantity} x {self.product_id}"

class SupplierPayment(SyncMixin, models.Model):
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="payments")
    amount = models.DecimalField(validators=[MinValueValidator(Decimal("0.01"))], **MONEY)
    from apps.billing.models import PaymentMode
    mode = models.CharField(max_length=5, choices=PaymentMode.choices)
    note = models.CharField(max_length=255, blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["supplier", "-created_at"]), models.Index(fields=["mode", "created_at"])]

    def __str__(self) -> str:
        return f"{self.amount} {self.mode} to {self.supplier_id}"

class SupplierPaymentAllocation(SyncMixin, models.Model):
    payment = models.ForeignKey(SupplierPayment, on_delete=models.PROTECT, related_name="allocations")
    purchase = models.ForeignKey(Purchase, on_delete=models.PROTECT, related_name="allocations")
    allocated_amount = models.DecimalField(validators=[MinValueValidator(Decimal("0.01"))], **MONEY)

    class Meta:
        indexes = [models.Index(fields=["purchase"])]
