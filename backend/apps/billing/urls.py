from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("customers", views.CustomerViewSet, basename="customer")
router.register("bills", views.BillViewSet, basename="bill")
router.register("payments", views.PaymentViewSet, basename="payment")
router.register("returns", views.SalesReturnViewSet, basename="sales-return")

urlpatterns = router.urls + [
    path("home-summary/", views.HomeSummaryView.as_view(), name="home-summary"),
    path("public-bills/<uuid:public_token>/pdf/", views.PublicBillPdfView.as_view(), name="public-bill-pdf"),
]
