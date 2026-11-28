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
        products = Product.objects.low_stock().select_related("category").order_by("name")
        return Response(self.get_serializer(products, many=True).data)


class SupplierViewSet(viewsets.ModelViewSet):
    serializer_class = SupplierSerializer
    http_method_names = NO_DELETE

    def get_queryset(self):
        qs = Supplier.objects.all()
        if search := self.request.query_params.get("search", "").strip():
            qs = qs.filter(Q(name__icontains=search) | Q(phone__icontains=search))
        return qs.order_by("name")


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
