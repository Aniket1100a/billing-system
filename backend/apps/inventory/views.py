from django.db.models import Count, Q
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Category, Product, Supplier, Purchase, SupplierPayment
from .serializers import CategorySerializer, ProductSerializer, SupplierSerializer, PurchaseSerializer, SupplierPaymentSerializer

NO_DELETE = ["get", "post", "put", "patch", "head", "options"]


class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        return Category.objects.annotate(product_count=Count("products")).order_by("name")

    def destroy(self, request, *args, **kwargs):
        # A category that still has products cannot be removed (PROTECT -> friendly 400).
        return super().destroy(request, *args, **kwargs)


class ProductViewSet(viewsets.ModelViewSet):
    """Products are never hard-deleted; set is_active=false to hide one."""

    serializer_class = ProductSerializer
    http_method_names = NO_DELETE

    def get_queryset(self):
        qs = Product.objects.select_related("category")
        params = self.request.query_params

        if params.get("include_inactive") != "1" and self.action == "list":
            qs = qs.filter(is_active=True)
        if search := params.get("search", "").strip():
            qs = qs.filter(Q(name__icontains=search) | Q(category__name__icontains=search))
        if category := params.get("category"):
            qs = qs.filter(category_id=category)
        if params.get("low_stock") == "1":
            qs = qs.low_stock()
        return qs.order_by("name")

    @action(detail=False, methods=["get"], url_path="low-stock", pagination_class=None)
    def low_stock(self, request):
        """Items at or below their minimum stock level (Home screen widget)."""
        products = Product.objects.low_stock().select_related("category").order_by("current_stock_base_units", "name")
        return Response(self.get_serializer(products, many=True).data)


class SupplierViewSet(viewsets.ModelViewSet):
    serializer_class = SupplierSerializer
    http_method_names = NO_DELETE

    def get_queryset(self):
        qs = Supplier.objects.all()
        if search := self.request.query_params.get("search", "").strip():
            qs = qs.filter(Q(name__icontains=search) | Q(phone__icontains=search))
        return qs.order_by("name")

    @action(detail=True, methods=["get"])
    def ledger(self, request, pk=None):
        from datetime import datetime, time

        from django.utils import timezone

        from .models import DocStatus

        supplier = self.get_object()
        purchases = Purchase.objects.filter(
            supplier=supplier,
            status=DocStatus.ACTIVE,
        ).order_by("-purchase_date", "-id")
        payments = SupplierPayment.objects.filter(supplier=supplier).prefetch_related("allocations__purchase").order_by("-created_at")

        transactions = []

        for purchase in purchases:
            transactions.append({
                "id": f"purchase_{purchase.id}",
                "date": timezone.make_aware(datetime.combine(purchase.purchase_date, time.min)),
                "type": "PURCHASE",
                "reference": purchase.supplier_bill_no or f"PUR-{purchase.id}",
                "amount": float(purchase.total_amount),
                "paid": float(purchase.paid_amount),
                "due": float(purchase.due_amount),
                "is_credit": True,
                "note": purchase.note,
            })

        for payment in payments:
            allocations = list(payment.allocations.all())
            transactions.append({
                "id": f"pay_{payment.id}",
                "date": payment.created_at,
                "type": "PAYMENT",
                "reference": payment.mode,
                "amount": float(payment.amount),
                "is_credit": False,
                "note": payment.note,
                "purchase_ref": allocations[0].purchase.supplier_bill_no if len(allocations) == 1 else None,
            })

        transactions.sort(key=lambda transaction: transaction["date"], reverse=True)

        return Response({
            "supplier": SupplierSerializer(supplier).data,
            "transactions": transactions,
        })


class PurchaseViewSet(viewsets.ModelViewSet):
    serializer_class = PurchaseSerializer
    http_method_names = NO_DELETE

    def get_queryset(self):
        qs = Purchase.objects.select_related("supplier").prefetch_related("items__product")
        if supplier := self.request.query_params.get("supplier"):
            qs = qs.filter(supplier_id=supplier)
        return qs.order_by("-purchase_date", "-id")

class SupplierPaymentViewSet(viewsets.ModelViewSet):
    serializer_class = SupplierPaymentSerializer
    http_method_names = ["post", "get", "options"]

    def get_queryset(self):
        qs = SupplierPayment.objects.select_related("supplier")
        if supplier := self.request.query_params.get("supplier"):
            qs = qs.filter(supplier_id=supplier)
        return qs.order_by("-created_at", "-id")
