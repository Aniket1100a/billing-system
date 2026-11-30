from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsOwnerWithPin


class ReportsStatusView(APIView):
    """Tiny endpoint the UI calls to check that the Reports lock is open.
    Every real report endpoint (Phase 5) uses the same IsOwnerWithPin permission."""

    permission_classes = [IsOwnerWithPin]

    def get(self, request):
        return Response({"unlocked": True})

from django.db.models import Sum, F, ExpressionWrapper, DecimalField
from django.utils import timezone
from apps.billing.models import Bill, BillItem, Customer
from apps.inventory.models import Product, Supplier, Purchase
from datetime import timedelta

class DashboardAPIView(APIView):
    permission_classes = [IsOwnerWithPin]

    def get(self, request):
        today = timezone.now().date()
        this_month_start = today.replace(day=1)

        # 1. Sales & Profit
        # Today's Sales
        today_bills = Bill.objects.filter(created_at__date=today, status="ACTIVE")
        today_sales = today_bills.aggregate(total=Sum('subtotal'))['total'] or 0

        # Today's Profit: (qty * selling_rate) - (base_units_deducted * cost_snapshot_wac)
        today_items = BillItem.objects.filter(bill__in=today_bills)
        today_profit = today_items.aggregate(
            profit=Sum(
                ExpressionWrapper(
                    (F('quantity') * F('selling_rate')) - (F('base_units_deducted') * F('cost_snapshot_wac')),
                    output_field=DecimalField()
                )
            )
        )['profit'] or 0

        # This Month's Sales
        month_bills = Bill.objects.filter(created_at__date__gte=this_month_start, status="ACTIVE")
        month_sales = month_bills.aggregate(total=Sum('subtotal'))['total'] or 0

        month_items = BillItem.objects.filter(bill__in=month_bills)
        month_profit = month_items.aggregate(
            profit=Sum(
                ExpressionWrapper(
                    (F('quantity') * F('selling_rate')) - (F('base_units_deducted') * F('cost_snapshot_wac')),
                    output_field=DecimalField()
                )
            )
        )['profit'] or 0

        # Total overall
        total_sales = Bill.objects.filter(status="ACTIVE").aggregate(total=Sum('subtotal'))['total'] or 0
        total_profit = BillItem.objects.filter(bill__status="ACTIVE").aggregate(
            profit=Sum(
                ExpressionWrapper(
                    (F('quantity') * F('selling_rate')) - (F('base_units_deducted') * F('cost_snapshot_wac')),
                    output_field=DecimalField()
                )
            )
        )['profit'] or 0

        # 2. Dues
        customer_dues = Customer.objects.aggregate(total=Sum('current_due_balance'))['total'] or 0
        supplier_dues = Supplier.objects.aggregate(total=Sum('current_due_balance'))['total'] or 0

        # 3. Stock Value (Active products)
        stock_value = Product.objects.filter(is_active=True).aggregate(
            val=Sum(
                ExpressionWrapper(
                    F('current_stock_base_units') * F('current_wac'),
                    output_field=DecimalField()
                )
            )
        )['val'] or 0

        # 4. Recent Bills for chart (last 7 days)
        last_7_days = [(today - timedelta(days=i)) for i in range(6, -1, -1)]
        chart_data = []
        for d in last_7_days:
            day_bills = Bill.objects.filter(created_at__date=d, status="ACTIVE")
            day_sales = day_bills.aggregate(total=Sum('subtotal'))['total'] or 0
            day_profit = BillItem.objects.filter(bill__in=day_bills).aggregate(
                profit=Sum(
                    ExpressionWrapper(
                        (F('quantity') * F('selling_rate')) - (F('base_units_deducted') * F('cost_snapshot_wac')),
                        output_field=DecimalField()
                    )
                )
            )['profit'] or 0
            chart_data.append({
                "date": d.strftime("%b %d"),
                "sales": float(day_sales),
                "profit": float(day_profit)
            })

        # 5. Top selling products this month
        top_items = BillItem.objects.filter(bill__created_at__date__gte=this_month_start, bill__status="ACTIVE") \
            .values("product__name") \
            .annotate(
                total_qty=Sum("quantity"),
                total_revenue=Sum(ExpressionWrapper(F('quantity') * F('selling_rate'), output_field=DecimalField()))
            ) \
            .order_by("-total_revenue")[:5]

        top_products = [
            {
                "name": item["product__name"],
                "qty": float(item["total_qty"] or 0),
                "revenue": float(item["total_revenue"] or 0)
            }
            for item in top_items
        ]

        # 6. Recent Bills
        recent = Bill.objects.filter(status="ACTIVE").select_related("customer").order_by("-created_at")[:5]
        recent_bills = [
            {
                "id": b.id,
                "bill_number": b.bill_number,
                "customer_name": b.customer.name if b.customer else "Walk-in",
                "grand_total": float(b.grand_total),
                "due_total": float(b.due_total),
                "created_at": b.created_at.strftime("%b %d, %I:%M %p")
            }
            for b in recent
        ]

        return Response({
            "sales": {
                "today": float(today_sales),
                "month": float(month_sales),
                "total": float(total_sales)
            },
            "profit": {
                "today": float(today_profit),
                "month": float(month_profit),
                "total": float(total_profit)
            },
            "dues": {
                "customers": float(customer_dues),
                "suppliers": float(supplier_dues)
            },
            "stock_value": float(stock_value),
            "chart": chart_data,
            "top_products": top_products,
            "recent_bills": recent_bills
        })
