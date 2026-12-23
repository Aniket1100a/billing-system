from django.contrib import admin
from django.urls import include, path
from django.http import JsonResponse


def health(request):
    return JsonResponse({"status": "ok", "service": "billing-system"})


urlpatterns = [
    path("", health, name="health"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("apps.accounts.urls")),
    path("api/inventory/", include("apps.inventory.urls")),
    path("api/billing/", include("apps.billing.urls")),
    path("api/reports/", include("apps.reports.urls")),
    path("api/sync/", include("apps.sync.urls")),
]
