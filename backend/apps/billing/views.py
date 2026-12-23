from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.views import APIView

from .models import Customer, Bill, Payment
from .serializers import CustomerSerializer, BillSerializer
from apps.inventory.models import Supplier, Product

class CustomerViewSet(viewsets.ModelViewSet):
    """Customers are never deleted (their bills and ledger must stay intact)."""

    serializer_class = CustomerSerializer
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        qs = Customer.objects.all()
        params = self.request.query_params
        if search := params.get("search", "").strip():
            qs = qs.filter(Q(name__icontains=search) | Q(phone__icontains=search))
        if params.get("with_dues") == "1":
            qs = qs.filter(current_due_balance__gt=0).order_by("-current_due_balance")
            return qs
        return qs.order_by("name")

    @action(detail=True, methods=["get"])
    def ledger(self, request, pk=None):
        customer = self.get_object()

        # Get bills
        bills = Bill.objects.filter(customer=customer).order_by("-created_at")

        # Get payments
        payments = Payment.objects.filter(customer=customer).order_by("-created_at")

        # We'll merge them into a single timeline sorted by date
        transactions = []

        for bill in bills:
            transactions.append({
                "id": f"bill_{bill.id}",
                "date": bill.created_at,
                "type": "BILL",
                "reference": bill.bill_number,
                "amount": float(bill.grand_total),
                "paid": float(bill.paid_total),
                "due": float(bill.due_total),
                "is_credit": False, # Debits customer (they owe us)
                "note": bill.note
            })

        for payment in payments:
            transactions.append({
                "id": f"pay_{payment.id}",
                "date": payment.created_at,
                "type": "PAYMENT",
                "reference": payment.mode,
                "amount": float(payment.amount),
                "is_credit": True, # Credits customer (reduces their due)
                "note": payment.note,
                # If a payment is linked exactly to one bill (e.g. advance), attach it
                "bill_ref": payment.allocations.first().bill.bill_number if payment.allocations.count() == 1 else None
            })

        # Sort by date descending
        transactions.sort(key=lambda x: x["date"], reverse=True)

        return Response({
            "customer": CustomerSerializer(customer).data,
            "transactions": transactions
        })

class BillViewSet(viewsets.ModelViewSet):
    serializer_class = BillSerializer
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        qs = Bill.objects.select_related("customer").prefetch_related("items__product")
        if customer := self.request.query_params.get("customer"):
            qs = qs.filter(customer_id=customer)
        return qs.order_by("-created_at", "-id")

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        bill = self.get_object()
        from .pdf import generate_bill_pdf

        pdf_bytes = generate_bill_pdf(bill)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{bill.bill_number}.pdf"'
        return response

class PublicBillPdfView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, public_token):
        bill = get_object_or_404(Bill.objects.select_related("customer").prefetch_related("items__product"), public_token=public_token)
        if bill.status != "ACTIVE":
            return HttpResponse("This bill is cancelled.", status=404, content_type="text/plain")

        from .pdf import generate_bill_pdf

        pdf_bytes = generate_bill_pdf(bill)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{bill.bill_number}.pdf"'
        return response

from .serializers import PaymentSerializer
class PaymentViewSet(viewsets.ModelViewSet):
    serializer_class = PaymentSerializer
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        qs = Payment.objects.select_related("customer")
        if customer := self.request.query_params.get("customer"):
            qs = qs.filter(customer_id=customer)
        return qs.order_by("-created_at", "-id")

from .models import SalesReturn
from .serializers import SalesReturnSerializer
class SalesReturnViewSet(viewsets.ModelViewSet):
    serializer_class = SalesReturnSerializer
    http_method_names = ["get", "post", "put", "patch", "head", "options"]

    def get_queryset(self):
        qs = SalesReturn.objects.select_related("customer", "bill").prefetch_related("items__product")
        if customer := self.request.query_params.get("customer"):
            qs = qs.filter(customer_id=customer)
        return qs.order_by("-created_at", "-id")

from django.db.models import Sum, F, ExpressionWrapper, DecimalField
from django.utils import timezone

class HomeSummaryView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        today = timezone.now().date()
        this_month_start = today.replace(day=1)

        today_sales = Bill.objects.filter(created_at__date=today, status="ACTIVE").aggregate(total=Sum('subtotal'))['total'] or 0
        month_sales = Bill.objects.filter(created_at__date__gte=this_month_start, status="ACTIVE").aggregate(total=Sum('subtotal'))['total'] or 0
        customer_dues = Customer.objects.aggregate(total=Sum('current_due_balance'))['total'] or 0
        supplier_dues = Supplier.objects.aggregate(total=Sum('current_due_balance'))['total'] or 0

        stock_value = Product.objects.filter(is_active=True).aggregate(
            val=Sum(
                ExpressionWrapper(
                    F('current_stock_base_units') * F('current_wac'),
                    output_field=DecimalField()
                )
            )
        )['val'] or 0

        return Response({
            "today_sales": float(today_sales),
            "month_sales": float(month_sales),
            "customer_dues": float(customer_dues),
            "supplier_dues": float(supplier_dues),
            "stock_value": float(stock_value)
        })
