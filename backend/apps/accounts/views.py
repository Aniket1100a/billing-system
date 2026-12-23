from django.conf import settings
from django.contrib.auth import authenticate
from django.db import transaction
from django.http import JsonResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

import json

from .models import User
from .permissions import IsOwner, make_pin_token
from .serializers import LoginSerializer, PinSetSerializer, PinVerifySerializer, UserSerializer

LOCKED_MSG = "Too many wrong attempts. Please try again after some time."
BAD_LOGIN_MSG = "Wrong username or password."


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AnonRateThrottle]

    def post(self, request):
        ser = LoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        username = ser.validated_data["username"].strip()
        password = ser.validated_data["password"]

        user = User.objects.filter(username__iexact=username).first()
        if user and user.is_login_locked():
            return Response({"detail": LOCKED_MSG}, status=status.HTTP_429_TOO_MANY_REQUESTS)

        authed = authenticate(request, username=user.username, password=password) if user else None
        if not authed:
            if user:
                user.register_failed_login()
            # Same message whether the username exists or not.
            return Response({"detail": BAD_LOGIN_MSG}, status=status.HTTP_401_UNAUTHORIZED)

        authed.register_successful_login()
        refresh = RefreshToken.for_user(authed)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": UserSerializer(authed).data,
        })


class MeView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)


class OwnerPinVerifyView(APIView):
    """Owner enters the 4-6 digit PIN -> gets a short-lived unlock token that must be
    sent as the X-Owner-Pin-Token header to open Reports."""

    permission_classes = [IsOwner]

    def post(self, request):
        ser = PinVerifySerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = request.user

        if not user.has_owner_pin:
            return Response({"detail": "No PIN has been set yet. Please set your Owner PIN first."},
                            status=status.HTTP_400_BAD_REQUEST)
        if user.is_pin_locked():
            return Response({"detail": LOCKED_MSG}, status=status.HTTP_429_TOO_MANY_REQUESTS)
        if not user.check_owner_pin(ser.validated_data["pin"]):
            if user.is_pin_locked():
                return Response({"detail": LOCKED_MSG}, status=status.HTTP_429_TOO_MANY_REQUESTS)
            return Response({"detail": "Wrong PIN."}, status=status.HTTP_401_UNAUTHORIZED)

        return Response({
            "pin_token": make_pin_token(user),
            "expires_in_seconds": settings.OWNER_PIN_TOKEN_MINUTES * 60,
        })


class OwnerPinSetView(APIView):
    """Set or change the Owner PIN. Needs the account password (and the current PIN if one exists)."""

    permission_classes = [IsOwner]

    def post(self, request):
        ser = PinSetSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = request.user

        if not user.check_password(ser.validated_data["password"]):
            return Response({"detail": "Wrong password."}, status=status.HTTP_400_BAD_REQUEST)
        if user.has_owner_pin:
            if user.is_pin_locked():
                return Response({"detail": LOCKED_MSG}, status=status.HTTP_429_TOO_MANY_REQUESTS)
            if not user.check_owner_pin(ser.validated_data.get("current_pin", "")):
                return Response({"detail": "Current PIN is wrong."}, status=status.HTTP_400_BAD_REQUEST)

        user.set_owner_pin(ser.validated_data["new_pin"])
        return Response({"detail": "PIN saved."})

from .models import ShopSettings

class ShopSettingsView(APIView):
    def get(self, request):
        settings = ShopSettings.load()
        return Response({
            "shop_name": settings.shop_name,
            "phone": settings.phone,
            "address": settings.address,
            "gstin": settings.gstin
        })

    def post(self, request):
        settings = ShopSettings.load()
        data = request.data

        # Simple manual update since it's just 4 fields
        if "shop_name" in data:
            settings.shop_name = data["shop_name"]
        if "phone" in data:
            settings.phone = data["phone"]
        if "address" in data:
            settings.address = data["address"]
        if "gstin" in data:
            settings.gstin = data["gstin"]

        settings.save()

        return Response({
            "shop_name": settings.shop_name,
            "phone": settings.phone,
            "address": settings.address,
            "gstin": settings.gstin
        })

class ResetDataView(APIView):
    permission_classes = [IsOwner]

    @transaction.atomic
    def post(self, request):
        password = request.data.get("password")
        if not request.user.check_password(password):
            return Response({"detail": "Incorrect password."}, status=status.HTTP_400_BAD_REQUEST)

        from apps.billing.models import Bill, BillItem, Payment, PaymentAllocation, Customer, SalesReturn, SalesReturnItem
        from apps.inventory.models import Purchase, PurchaseItem, Supplier, Product, Category, StockMovement, SupplierPayment, SupplierPaymentAllocation
        from apps.sync.models import SyncOutbox, SyncConflict

        PaymentAllocation.objects.all().delete()
        SupplierPaymentAllocation.objects.all().delete()
        BillItem.objects.all().delete()
        PurchaseItem.objects.all().delete()
        SalesReturnItem.objects.all().delete()

        Payment.objects.all().delete()
        SupplierPayment.objects.all().delete()
        SalesReturn.objects.all().delete()
        StockMovement.objects.all().delete()
        Bill.objects.all().delete()
        Purchase.objects.all().delete()

        Customer.objects.all().delete()
        Supplier.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()

        SyncOutbox.objects.all().delete()
        SyncConflict.objects.all().delete()

        shop_settings = ShopSettings.load()
        shop_settings.next_non_gst_number = 1001
        shop_settings.next_gst_number = 1
        shop_settings.save()

        return Response({"detail": "All data has been successfully deleted."})


BACKUP_MODELS = (
    "accounts.shopsettings",
    "inventory.category",
    "billing.customer",
    "inventory.supplier",
    "inventory.product",
    "inventory.purchase",
    "inventory.purchaseitem",
    "billing.bill",
    "billing.billitem",
    "billing.payment",
    "billing.paymentallocation",
    "inventory.supplierpayment",
    "inventory.supplierpaymentallocation",
    "inventory.stockmovement",
    "billing.salesreturn",
    "billing.salesreturnitem",
)


class ExportDataView(APIView):
    permission_classes = [IsOwner]

    def get(self, request):
        from django.apps import apps
        from apps.sync.service import sync_payload

        records = []
        for model_label in BACKUP_MODELS:
            app_label, model_name = model_label.split(".", 1)
            model = apps.get_model(app_label, model_name)
            for instance in model.objects.all().order_by("pk"):
                records.append(sync_payload(instance))

        backup = {
            "format": "shop-billing-backup",
            "version": 1,
            "exported_at": timezone.now().isoformat(),
            "record_count": len(records),
            "records": records,
        }
        return JsonResponse(backup)


class ImportDataView(APIView):
    permission_classes = [IsOwner]

    @transaction.atomic
    def post(self, request):
        password = request.data.get("password")
        backup = request.data.get("backup")

        if not request.user.check_password(password or ""):
            return Response({"detail": "Incorrect password."}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(backup, dict):
            return Response({"detail": "Invalid backup file."}, status=status.HTTP_400_BAD_REQUEST)
        if backup.get("format") != "shop-billing-backup":
            return Response({"detail": "This file is not a valid Shop Billing backup."}, status=status.HTTP_400_BAD_REQUEST)
        if backup.get("version") != 1:
            return Response({"detail": "Unsupported backup version."}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(backup.get("records"), list):
            return Response({"detail": "Backup contains no valid records list."}, status=status.HTTP_400_BAD_REQUEST)

        from django.apps import apps
        from apps.billing.models import Bill, BillItem, Payment, PaymentAllocation, Customer, SalesReturn, SalesReturnItem
        from apps.inventory.models import Purchase, PurchaseItem, Supplier, Product, Category, StockMovement, SupplierPayment, SupplierPaymentAllocation
        from apps.sync.models import SyncConflict, SyncDevice, SyncOutbox
        from apps.sync.service import apply_cloud_record, get_sync_model, sync_payload

        allowed = set(BACKUP_MODELS)
        for record in backup["records"]:
            if not isinstance(record, dict) or record.get("model") not in allowed:
                return Response(
                    {"detail": "Backup contains an unsupported or invalid record."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        PaymentAllocation.objects.all().delete()
        SupplierPaymentAllocation.objects.all().delete()
        BillItem.objects.all().delete()
        PurchaseItem.objects.all().delete()
        SalesReturnItem.objects.all().delete()

        Payment.objects.all().delete()
        SupplierPayment.objects.all().delete()
        SalesReturn.objects.all().delete()
        StockMovement.objects.all().delete()
        Bill.objects.all().delete()
        Purchase.objects.all().delete()

        Customer.objects.all().delete()
        Supplier.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()

        SyncOutbox.objects.all().delete()
        SyncConflict.objects.all().delete()

        imported = 0
        rejected = []
        records = sorted(
            backup["records"],
            key=lambda record: BACKUP_MODELS.index(record["model"])
        )

        for record in records:
            try:
                result = apply_cloud_record(record)
                if result["status"] == "accepted":
                    imported += 1
                else:
                    rejected.append({"sync_id": record.get("sync_id"), "status": result["status"]})
            except Exception as exc:
                return Response(
                    {"detail": f"Could not import {record.get('model', 'record')}: {exc}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        SyncDevice.objects.filter(device_id=getattr(settings, "SYNC_DEVICE_ID", "")).update(last_pulled_at=None)

        # Queue the restored local rows for cloud upload.
        for model_label in BACKUP_MODELS:
            model = get_sync_model(model_label)
            for instance in model.objects.all().iterator():
                envelope = sync_payload(instance)
                SyncOutbox.objects.create(
                    model_label=envelope["model"],
                    sync_id=instance.sync_id,
                    sync_version=instance.sync_version,
                    payload=envelope,
                    status=SyncOutbox.STATUS_PENDING,
                )

        return Response({
            "detail": "Backup imported successfully.",
            "imported": imported,
            "rejected": rejected,
        })
