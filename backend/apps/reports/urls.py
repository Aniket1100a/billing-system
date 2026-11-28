from django.urls import path

from . import views

urlpatterns = [
    path("status/", views.ReportsStatusView.as_view(), name="reports-status"),
    path("dashboard/", views.DashboardAPIView.as_view(), name="reports-dashboard"),
]
