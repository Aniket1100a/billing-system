from rest_framework import serializers

from .models import ShopSettings, User


class UserSerializer(serializers.ModelSerializer):
    has_owner_pin = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "role", "has_owner_pin"]
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class PinVerifySerializer(serializers.Serializer):
    pin = serializers.CharField(min_length=4, max_length=6)


class PinSetSerializer(serializers.Serializer):
    password = serializers.CharField(trim_whitespace=False)      # account password, always required
    current_pin = serializers.CharField(required=False, allow_blank=True)
    new_pin = serializers.RegexField(r"^\d{4,6}$", error_messages={"invalid": "PIN must be 4 to 6 digits."})


class ShopSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShopSettings
        fields = ["shop_name", "address", "phone", "gstin", "non_gst_prefix", "gst_prefix"]
