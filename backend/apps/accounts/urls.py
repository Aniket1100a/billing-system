from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from . import views

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path("me/", views.MeView.as_view(), name="me"),
    path("owner-pin/verify/", views.OwnerPinVerifyView.as_view(), name="owner-pin-verify"),
    path("owner-pin/set/", views.OwnerPinSetView.as_view(), name="owner-pin-set"),
    path("settings/", views.ShopSettingsView.as_view(), name="shop-settings"),
    path("reset-data/", views.ResetDataView.as_view(), name="reset-data"),
    path("export-data/", views.ExportDataView.as_view(), name="export-data"),
    path("import-data/", views.ImportDataView.as_view(), name="import-data"),
]
