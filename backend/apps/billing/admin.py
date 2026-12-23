from django.contrib import admin

from .models import (Bill, BillItem, Customer, Payment, PaymentAllocation,
                     SalesReturn, SalesReturnItem)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "current_due_balance")
    search_fields = ("name", "phone")
    readonly_fields = ("current_due_balance",)


class BillItemInline(admin.TabularInline):
    model = BillItem
    extra = 0
    can_delete = False


@admin.register(Bill)
class BillAdmin(admin.ModelAdmin):
    list_display = ("bill_number", "customer", "grand_total", "due_total", "status", "created_at")
    list_filter = ("status", "is_gst")
    search_fields = ("bill_number", "customer__name", "customer__phone")
    inlines = [BillItemInline]

    def has_delete_permission(self, request, obj=None):
        return False


class AllocationInline(admin.TabularInline):
    model = PaymentAllocation
    extra = 0
    can_delete = False


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ("created_at", "customer", "amount", "mode", "direction")
    list_filter = ("mode", "direction")
    inlines = [AllocationInline]

    def has_delete_permission(self, request, obj=None):
        return False


class ReturnItemInline(admin.TabularInline):
    model = SalesReturnItem
    extra = 0
    can_delete = False


@admin.register(SalesReturn)
class SalesReturnAdmin(admin.ModelAdmin):
    list_display = ("id", "customer", "total_amount", "settlement_mode", "created_at")
    inlines = [ReturnItemInline]

    def has_delete_permission(self, request, obj=None):
        return False
