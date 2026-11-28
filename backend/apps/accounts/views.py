from django.conf import settings
from django.contrib.auth import authenticate
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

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

from django.db import transaction

class ResetDataView(APIView):
    permission_classes = [IsOwner]

    @transaction.atomic
    def post(self, request):
        password = request.data.get("password")
        if not request.user.check_password(password):
            return Response({"detail": "Incorrect password."}, status=status.HTTP_400_BAD_REQUEST)

        from apps.billing.models import Bill, BillItem, Payment, PaymentAllocation, Customer, SalesReturn, SalesReturnItem
        from apps.inventory.models import Purchase, PurchaseItem, Supplier, Product, Category, StockMovement, SupplierPayment, SupplierPaymentAllocation

        # 1. Delete child allocations and line items first (avoids ProtectedError)
        PaymentAllocation.objects.all().delete()
        SupplierPaymentAllocation.objects.all().delete()
        BillItem.objects.all().delete()
        PurchaseItem.objects.all().delete()
        SalesReturnItem.objects.all().delete()

        # 2. Delete transaction records
        Payment.objects.all().delete()
        SupplierPayment.objects.all().delete()
        SalesReturn.objects.all().delete()
        StockMovement.objects.all().delete()
        Bill.objects.all().delete()
        Purchase.objects.all().delete()

        # 3. Delete root entities
        Customer.objects.all().delete()
        Supplier.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()

        # 4. Reset counter numbers
        settings = ShopSettings.load()
        settings.next_non_gst_number = 1001
        settings.next_gst_number = 1
        settings.save()

        return Response({"detail": "All data has been successfully deleted."})
        SalesReturn.objects.all().delete()
        Purchase.objects.all().delete()
        SupplierPayment.objects.all().delete()
        StockMovement.objects.all().delete()

        # Delete entities
        Customer.objects.all().delete()
        Supplier.objects.all().delete()
        Product.objects.all().delete()
        Category.objects.all().delete()

        return Response({"detail": "All data has been successfully deleted."})
