from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import ShopSettings, User


@admin.register(User)
class AppUserAdmin(UserAdmin):
    list_display = ("username", "first_name", "last_name", "role", "is_active", "locked_until")
    list_filter = ("role", "is_active")
    fieldsets = UserAdmin.fieldsets + (
        ("Shop access", {"fields": ("role", "failed_login_attempts", "locked_until",
                                    "failed_pin_attempts", "pin_locked_until")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + ((None, {"fields": ("role",)}),)


@admin.register(ShopSettings)
class ShopSettingsAdmin(admin.ModelAdmin):
    pass
