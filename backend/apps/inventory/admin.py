from django.contrib import admin

from .models import Category, Product, Purchase, PurchaseItem, StockMovement, Supplier


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "base_unit", "pack_unit", "conversion_factor",
                    "current_stock_base_units", "min_stock_threshold", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("name",)
    readonly_fields = ("current_stock_base_units", "current_wac")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("created_at", "product", "movement_type", "quantity_base_units", "reference_id", "created_by")
    list_filter = ("movement_type",)
    search_fields = ("product__name", "reference_id")

    # The stock log is append-only: view it, never edit or delete it here.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "current_due_balance")
    search_fields = ("name", "phone")
    readonly_fields = ("current_due_balance",)


class PurchaseItemInline(admin.TabularInline):
    model = PurchaseItem
    extra = 0
    can_delete = False


@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ("id", "supplier", "purchase_date", "total_amount", "due_amount", "status")
    list_filter = ("status",)
    inlines = [PurchaseItemInline]

    def has_delete_permission(self, request, obj=None):
        return False
