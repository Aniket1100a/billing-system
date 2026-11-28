"""
Sample data seed script.
Run: python seed_data.py   (from backend/ folder)
Creates: 10 customers, 10 suppliers, products, 1 month of bills/purchases/payments.
"""
import os, sys, django, random
from decimal import Decimal

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.contrib.auth import get_user_model
from django.utils import timezone
from datetime import timedelta, datetime

from apps.billing.models import (
    Customer, Bill, BillItem, Payment, PaymentAllocation, PaymentDirection
)
from apps.inventory.models import (
    Category, Product, Supplier, Purchase, PurchaseItem,
    StockMovement, MovementType, DocStatus,
    SupplierPayment, SupplierPaymentAllocation
)

User = get_user_model()

admin = User.objects.filter(is_superuser=True).first()
if not admin:
    print("ERROR: No superuser found. Run createsuperuser first.")
    sys.exit(1)

print(f"Using admin: {admin.username}")

NOW  = timezone.now()
START = NOW - timedelta(days=30)

def rdate(days_ago_min=0, days_ago_max=30):
    delta = random.randint(days_ago_min, days_ago_max)
    return NOW - timedelta(days=delta)

# ── CATEGORIES ──────────────────────────────────────────────────────────────
print("Creating categories...")
cat_packaging, _ = Category.objects.get_or_create(name="Packaging")
cat_tapes,      _ = Category.objects.get_or_create(name="Tapes & Adhesives")
cat_crates,     _ = Category.objects.get_or_create(name="Crates & Trays")
cat_paper,      _ = Category.objects.get_or_create(name="Paper & Waste")

# ── PRODUCTS ─────────────────────────────────────────────────────────────────
print("Creating products...")
PRODUCTS_DEF = [
    # (name, category, base_unit, pack_unit, conv_factor, opening_stock, wac, min_threshold)
    ("Nayak Box",          cat_packaging, "Piece", "Bundle", 10,  200, Decimal("12.00"),  20),
    ("Apple Box",          cat_packaging, "Piece", "Bundle", 10,  150, Decimal("18.00"),  20),
    ("Mango Box",          cat_packaging, "Piece", "Bundle", 10,  100, Decimal("15.00"),  15),
    ("Gum Tape 2\"",       cat_tapes,     "Roll",  "Box",    24,  300, Decimal("22.00"),  30),
    ("Gum Tape 3\"",       cat_tapes,     "Roll",  "Box",    24,  200, Decimal("35.00"),  20),
    ("Brown Tape",         cat_tapes,     "Roll",  "Box",    24,  150, Decimal("18.00"),  20),
    ("Paper Katran",       cat_paper,     "Kg",    None,      1,  500, Decimal("5.00"),   50),
    ("Crate 10kg",         cat_crates,    "Piece", None,      1,   80, Decimal("95.00"),  10),
    ("Crate 20kg",         cat_crates,    "Piece", None,      1,   60, Decimal("150.00"), 10),
    ("Bubble Wrap Roll",   cat_packaging, "Roll",  None,      1,   40, Decimal("180.00"),  5),
    ("Stretch Film Roll",  cat_packaging, "Roll",  None,      1,   30, Decimal("210.00"),  5),
    ("Rope (50m)",         cat_packaging, "Piece", None,      1,  120, Decimal("40.00"),  10),
]

products = {}
for name, cat, base_unit, pack_unit, conv, qty, wac, min_th in PRODUCTS_DEF:
    p, created = Product.objects.get_or_create(
        name=name,
        defaults=dict(
            category=cat,
            base_unit=base_unit,
            pack_unit=pack_unit,
            conversion_factor=Decimal(str(conv)),
            current_stock_base_units=Decimal(str(qty)),
            current_wac=wac,
            min_stock_threshold=Decimal(str(min_th)),
            is_active=True,
        )
    )
    if created:
        StockMovement.objects.create(
            product=p,
            movement_type=MovementType.ADJUSTMENT,
            quantity_base_units=Decimal(str(qty)),
            reference_id=f"PRODUCT:{p.pk}",
            note="Opening stock",
            created_by=admin,
        )
    products[name] = p
    print(f"  {'Created' if created else 'Exists '}: {name}")

# ── SUPPLIERS ────────────────────────────────────────────────────────────────
print("Creating suppliers...")
SUPPLIERS_DATA = [
    ("Ramesh Traders",       "9823001001", "Pune Market, Pune"),
    ("Suresh Packaging Co.", "9823001002", "MIDC, Nashik"),
    ("Patel Box Depot",      "9823001003", "Surat, Gujarat"),
    ("Krishna Plastics",     "9823001004", "Kolhapur, Maharashtra"),
    ("Shiv Shakti Stores",   "9823001005", "Aurangabad, Maharashtra"),
    ("Ganga Traders",        "9823001006", "Nagpur, Maharashtra"),
    ("Mahavir Supplies",     "9823001007", "Solapur, Maharashtra"),
    ("Om Sai Packaging",     "9823001008", "Latur, Maharashtra"),
    ("Balaji Box Works",     "9823001009", "Jalgaon, Maharashtra"),
    ("New India Traders",    "9823001010", "Dhule, Maharashtra"),
]

suppliers = []
for name, phone, addr in SUPPLIERS_DATA:
    s, created = Supplier.objects.get_or_create(
        phone=phone,
        defaults=dict(name=name, address=addr, gstin="", current_due_balance=Decimal("0"))
    )
    suppliers.append(s)
    print(f"  {'Created' if created else 'Exists '}: {name}")

# ── CUSTOMERS ────────────────────────────────────────────────────────────────
print("Creating customers...")
CUSTOMERS_DATA = [
    ("Aniket Baral",    "7057764142", "S B Patil College, Pune"),
    ("Rahul Patil",     "9765001001", "Hadapsar, Pune"),
    ("Sunil Sharma",    "9765001002", "Kothrud, Pune"),
    ("Priya Desai",     "9765001003", "Viman Nagar, Pune"),
    ("Manoj Kumar",     "9765001004", "Pimpri, Pune"),
    ("Sneha Joshi",     "9765001005", "Deccan, Pune"),
    ("Vikram Pawar",    "9765001006", "Chinchwad, Pune"),
    ("Pooja Kulkarni",  "9765001007", "Wakad, Pune"),
    ("Amit Nair",       "9765001008", "Baner, Pune"),
    ("Deepak More",     "9765001009", "Kondhwa, Pune"),
]

customers = []
for name, phone, addr in CUSTOMERS_DATA:
    c, created = Customer.objects.get_or_create(
        phone=phone,
        defaults=dict(name=name, address=addr, gstin="", current_due_balance=Decimal("0"))
    )
    customers.append(c)
    print(f"  {'Created' if created else 'Exists '}: {name}")

# ── HELPER: generate bill number ─────────────────────────────────────────────
def next_bill_number():
    last_bill = Bill.objects.order_by('id').last()
    count = 1001
    if last_bill and last_bill.bill_number.startswith("INV-"):
        try:
            count = int(last_bill.bill_number.split('-')[-1]) + 1
        except ValueError:
            pass
    return f"INV-{count}"

def next_pur_number():
    last_purch = Purchase.objects.order_by('id').last()
    count = 1001
    if last_purch and last_purch.supplier_bill_no.startswith("PUR-"):
        try:
            count = int(last_purch.supplier_bill_no.split('-')[-1]) + 1
        except ValueError:
            pass
    return f"PUR-{count}"

# ── PURCHASES (stock in) ─────────────────────────────────────────────────────
print("\nCreating purchases...")

PURCHASE_SCENARIOS = [
    # (supplier_idx, [(product_name, qty, unit_type, buying_price)], paid_fraction, days_ago)
    (0, [("Nayak Box", 20, "PACK", Decimal("110")), ("Apple Box", 15, "PACK", Decimal("165"))], 1.0,   28),
    (1, [("Gum Tape 2\"", 5, "PACK", Decimal("500")), ("Gum Tape 3\"", 3, "PACK", Decimal("800"))], 0.5, 25),
    (2, [("Crate 10kg", 30, "BASE", Decimal("85")), ("Crate 20kg", 20, "BASE", Decimal("140"))],  0.0,  22),
    (3, [("Paper Katran", 200, "BASE", Decimal("4.5")), ("Bubble Wrap Roll", 5, "BASE", Decimal("170"))], 1.0, 20),
    (4, [("Nayak Box", 10, "PACK", Decimal("108")), ("Mango Box", 10, "PACK", Decimal("140"))],   0.5,  18),
    (5, [("Brown Tape", 4, "PACK", Decimal("420")), ("Stretch Film Roll", 4, "BASE", Decimal("200"))], 1.0, 15),
    (6, [("Rope (50m)", 50, "BASE", Decimal("38")), ("Crate 10kg", 20, "BASE", Decimal("88"))],   0.0,  12),
    (7, [("Apple Box", 20, "PACK", Decimal("168")), ("Gum Tape 2\"", 3, "PACK", Decimal("495"))], 1.0,  10),
    (8, [("Paper Katran", 300, "BASE", Decimal("4.8")), ("Mango Box", 8, "PACK", Decimal("142"))], 0.5,  6),
    (9, [("Nayak Box", 15, "PACK", Decimal("112")), ("Crate 20kg", 10, "BASE", Decimal("145"))],  0.0,   2),
]

for sup_idx, items_def, paid_frac, days_ago in PURCHASE_SCENARIOS:
    supplier = suppliers[sup_idx]
    pdate    = (NOW - timedelta(days=days_ago)).date()
    total    = sum(
        (p.conversion_factor if ut == "PACK" else Decimal("1")) * qty * price
        for pname, qty, ut, price in items_def
        for p in [products[pname]]
    )
    # Recalculate properly
    total = Decimal("0")
    for pname, qty, ut, price in items_def:
        total += Decimal(str(qty)) * price

    paid_amt  = (total * Decimal(str(paid_frac))).quantize(Decimal("0.01"))
    due_amt   = total - paid_amt

    pur = Purchase.objects.create(
        supplier=supplier,
        supplier_bill_no=next_pur_number(),
        purchase_date=pdate,
        total_amount=total,
        paid_amount=paid_amt,
        due_amount=due_amt,
        status=DocStatus.ACTIVE,
        created_by=admin,
        note="",
    )
    # Stock update
    for pname, qty, ut, price in items_def:
        prod = products[pname]
        qty_d = Decimal(str(qty))
        base_units = prod.to_base_units(qty_d, ut)
        cpu = price / prod.conversion_factor if ut == "PACK" else price

        PurchaseItem.objects.create(
            purchase=pur,
            product=prod,
            unit_type=ut,
            quantity=qty_d,
            base_units_added=base_units,
            buying_price=price,
            cost_per_base_unit=cpu,
            line_total=qty_d * price,
        )
        old_qty = prod.current_stock_base_units
        old_wac = prod.current_wac
        new_qty = old_qty + base_units
        new_wac = ((old_qty * old_wac) + (base_units * cpu)) / new_qty if new_qty > 0 else old_wac
        prod.current_stock_base_units = new_qty
        prod.current_wac = new_wac
        prod.save(update_fields=["current_stock_base_units", "current_wac"])

        StockMovement.objects.create(
            product=prod,
            movement_type=MovementType.PURCHASE,
            quantity_base_units=base_units,
            reference_id=f"PURCHASE:{pur.pk}",
            note="",
            created_by=admin,
        )

    supplier.current_due_balance += due_amt
    supplier.save(update_fields=["current_due_balance"])

    # Supplier payment if partially/fully paid
    if paid_amt > 0:
        spay = SupplierPayment.objects.create(
            supplier=supplier,
            amount=paid_amt,
            mode=random.choice(["CASH", "UPI", "BANK"]),
            note=f"Payment for {pur.supplier_bill_no}",
            created_by=admin,
        )
        SupplierPaymentAllocation.objects.create(
            payment=spay, purchase=pur, allocated_amount=paid_amt
        )

    print(f"  PUR {pur.supplier_bill_no} | {supplier.name} | ₹{total} | paid={paid_frac*100:.0f}%")

# ── SALES BILLS ───────────────────────────────────────────────────────────────
print("\nCreating sales bills...")

from apps.inventory.models import DocStatus as DS

# Scenario: (cust_idx, [(product, qty, unit_type, rate)], paid_fraction, days_ago)
BILL_SCENARIOS = [
    # Full payment on the spot
    (0, [("Nayak Box", 5, "PACK", Decimal("150")), ("Gum Tape 2\"", 2, "PACK", Decimal("600"))], 1.0, 29),
    (1, [("Apple Box", 3, "PACK", Decimal("220")), ("Brown Tape", 1, "PACK", Decimal("500"))],   1.0, 27),
    (2, [("Crate 10kg", 10, "BASE", Decimal("120")), ("Rope (50m)", 5, "BASE", Decimal("55"))],  1.0, 25),
    # Partial payment
    (3, [("Nayak Box", 8, "PACK", Decimal("148")), ("Mango Box", 4, "PACK", Decimal("190"))],    0.5, 24),
    (4, [("Paper Katran", 100, "BASE", Decimal("7")), ("Bubble Wrap Roll", 2, "BASE", Decimal("230"))], 0.5, 22),
    (5, [("Gum Tape 3\"", 3, "PACK", Decimal("950")), ("Stretch Film Roll", 2, "BASE", Decimal("260"))], 0.5, 20),
    # No payment (full due)
    (6, [("Crate 20kg", 8, "BASE", Decimal("190")), ("Apple Box", 5, "PACK", Decimal("215"))],   0.0, 18),
    (7, [("Nayak Box", 10, "PACK", Decimal("145")), ("Gum Tape 2\"", 4, "PACK", Decimal("590"))], 0.0, 15),
    # Full payment
    (8, [("Mango Box", 6, "PACK", Decimal("185")), ("Brown Tape", 2, "PACK", Decimal("490"))],   1.0, 12),
    (9, [("Rope (50m)", 10, "BASE", Decimal("58")), ("Paper Katran", 50, "BASE", Decimal("7"))],  1.0, 10),
    # Partial payment — different customers
    (0, [("Crate 10kg", 5, "BASE", Decimal("125")), ("Stretch Film Roll", 1, "BASE", Decimal("255"))], 0.5, 8),
    (1, [("Apple Box", 8, "PACK", Decimal("218")), ("Gum Tape 3\"", 2, "PACK", Decimal("945"))], 0.0,  7),
    (2, [("Nayak Box", 12, "PACK", Decimal("152")), ("Crate 20kg", 4, "BASE", Decimal("188"))],  1.0,  5),
    (3, [("Bubble Wrap Roll", 3, "BASE", Decimal("235")), ("Brown Tape", 3, "PACK", Decimal("495"))], 0.5, 4),
    (4, [("Paper Katran", 80, "BASE", Decimal("7")), ("Rope (50m)", 6, "BASE", Decimal("56"))],   1.0,  3),
    (5, [("Gum Tape 2\"", 6, "PACK", Decimal("595")), ("Mango Box", 5, "PACK", Decimal("188"))], 0.0,  2),
    (6, [("Apple Box", 4, "PACK", Decimal("220")), ("Crate 10kg", 8, "BASE", Decimal("122"))],   1.0,  1),
    (7, [("Nayak Box", 7, "PACK", Decimal("150")), ("Gum Tape 3\"", 1, "PACK", Decimal("952"))], 0.5,  0),
]

MODES = ["CASH", "UPI", "BANK"]

for cust_idx, items_def, paid_frac, days_ago in BILL_SCENARIOS:
    customer = customers[cust_idx]
    created_at = NOW - timedelta(days=days_ago)

    subtotal = sum(Decimal(str(qty)) * rate for _, qty, _, rate in items_def)
    grand_total = subtotal
    paid_total  = (grand_total * Decimal(str(paid_frac))).quantize(Decimal("0.01"))
    due_total   = grand_total - paid_total

    bill_number = next_bill_number()

    bill = Bill.objects.create(
        bill_number=bill_number,
        is_gst=False,
        customer=customer,
        subtotal=subtotal,
        tax_total=Decimal("0"),
        grand_total=grand_total,
        paid_total=paid_total,
        due_total=due_total,
        status=DocStatus.ACTIVE,
        created_by=admin,
        note="",
    )
    # Backdate
    Bill.objects.filter(pk=bill.pk).update(created_at=created_at)

    for pname, qty, ut, rate in items_def:
        prod = products[pname]
        qty_d = Decimal(str(qty))
        base_units = prod.to_base_units(qty_d, ut)

        BillItem.objects.create(
            bill=bill,
            product=prod,
            unit_type=ut,
            quantity=qty_d,
            base_units_deducted=base_units,
            selling_rate=rate,
            tax_rate=Decimal("0"),
            tax_amount=Decimal("0"),
            line_total=qty_d * rate,
            cost_snapshot_wac=prod.current_wac,
        )
        prod.current_stock_base_units -= base_units
        prod.save(update_fields=["current_stock_base_units"])

        StockMovement.objects.create(
            product=prod,
            movement_type=MovementType.SALE,
            quantity_base_units=base_units,
            reference_id=f"BILL:{bill.pk}",
            note="",
            created_by=admin,
        )

    # Payment
    if paid_total > 0:
        mode = random.choice(MODES)
        pay = Payment.objects.create(
            customer=customer,
            amount=paid_total,
            mode=mode,
            direction=PaymentDirection.IN,
            note=f"Payment for {bill_number}",
            created_by=admin,
        )
        Payment.objects.filter(pk=pay.pk).update(created_at=created_at)
        PaymentAllocation.objects.create(payment=pay, bill=bill, allocated_amount=paid_total)
        bill.paid_total = paid_total
        bill.save(update_fields=["paid_total"])

    # Update customer balance
    customer.current_due_balance += due_total
    customer.save(update_fields=["current_due_balance"])

    print(f"  {bill_number} | {customer.name:<18} | ₹{grand_total:>8} | paid={paid_frac*100:.0f}% | {days_ago}d ago")

# ── STANDALONE PAYMENTS (customers clearing old dues) ─────────────────────────
print("\nCreating standalone customer payments...")
# A few customers pay off some dues separately
STANDALONE = [
    (3, Decimal("500"),  "CASH", 3),
    (6, Decimal("1000"), "UPI",  5),
    (7, Decimal("800"),  "CASH", 2),
    (5, Decimal("600"),  "UPI",  1),
]
for cust_idx, amount, mode, days_ago in STANDALONE:
    customer = customers[cust_idx]
    if customer.current_due_balance <= 0:
        continue
    pay_amt = min(amount, customer.current_due_balance)
    pay = Payment.objects.create(
        customer=customer,
        amount=pay_amt,
        mode=mode,
        direction=PaymentDirection.IN,
        note="Partial due clearance",
        created_by=admin,
    )
    Payment.objects.filter(pk=pay.pk).update(created_at=NOW - timedelta(days=days_ago))

    # Allocate to oldest unpaid bills
    remaining = pay_amt
    for b in Bill.objects.filter(customer=customer, due_total__gt=0).order_by("created_at"):
        if remaining <= 0:
            break
        alloc = min(remaining, b.due_total)
        PaymentAllocation.objects.create(payment=pay, bill=b, allocated_amount=alloc)
        b.paid_total += alloc
        b.due_total  -= alloc
        b.save(update_fields=["paid_total", "due_total"])
        remaining -= alloc

    customer.current_due_balance -= pay_amt
    customer.save(update_fields=["current_due_balance"])
    print(f"  {customer.name} paid ₹{pay_amt} via {mode}")

print("\n✅ Seed complete!")
print(f"   Customers : {Customer.objects.count()}")
print(f"   Suppliers : {Supplier.objects.count()}")
print(f"   Products  : {Product.objects.count()}")
print(f"   Bills     : {Bill.objects.count()}")
print(f"   Purchases : {Purchase.objects.count()}")
