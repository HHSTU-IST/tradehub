from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from .models import ShippingAddress

User = get_user_model()


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    email = serializers.EmailField(required=True)

    class Meta:
        model = User
        fields = ("id", "username", "email", "password", "first_name", "last_name")
        read_only_fields = ("id",)

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("Username is already taken.")
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("Email is already registered.")
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")
        return User.objects.create_user(password=password, **validated_data)


class ScanLoginConfirmSerializer(serializers.Serializer):
    session_id = serializers.UUIDField()
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=1)


class ScanLoginCompleteSerializer(serializers.Serializer):
    session_id = serializers.UUIDField()
    login_ticket = serializers.CharField(max_length=255)


class AdminLoginSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(write_only=True, min_length=1)


class UserProfileQuerySerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "date_joined",
            "last_login",
        )
        read_only_fields = fields


class UserProfileUpdateSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    current_password = serializers.CharField(write_only=True, min_length=1)
    email = serializers.EmailField(required=False)
    first_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    last_name = serializers.CharField(required=False, allow_blank=True, max_length=150)

    def validate(self, attrs):
        username = attrs["username"]
        current_password = attrs["current_password"]

        user = authenticate(username=username, password=current_password)
        if user is None:
            raise serializers.ValidationError(
                {"current_password": "Current password is incorrect."}
            )

        next_email = attrs.get("email")
        if next_email and User.objects.filter(email__iexact=next_email).exclude(
            id=user.id
        ).exists():
            raise serializers.ValidationError(
                {"email": "Email is already registered by another account."}
            )

        attrs["user"] = user
        return attrs


class UserCredentialSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    current_password = serializers.CharField(write_only=True, min_length=1)

    def validate(self, attrs):
        user = authenticate(
            username=attrs["username"],
            password=attrs["current_password"],
        )
        if user is None:
            raise serializers.ValidationError(
                {"current_password": "Current password is incorrect."}
            )
        attrs["user"] = user
        return attrs


class AddressListQuerySerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)


class ShippingAddressSerializer(serializers.ModelSerializer):
    full_address = serializers.SerializerMethodField()

    class Meta:
        model = ShippingAddress
        fields = (
            "id",
            "recipient_name",
            "phone",
            "province",
            "city",
            "district",
            "address_line",
            "postal_code",
            "is_default",
            "full_address",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "full_address", "created_at", "updated_at")

    def get_full_address(self, obj):
        segments = [obj.province, obj.city, obj.district, obj.address_line]
        return " ".join(segment for segment in segments if segment)


class ShippingAddressCreateSerializer(UserCredentialSerializer):
    recipient_name = serializers.CharField(max_length=50)
    phone = serializers.CharField(max_length=32)
    province = serializers.CharField(max_length=50)
    city = serializers.CharField(max_length=50)
    district = serializers.CharField(required=False, allow_blank=True, max_length=50)
    address_line = serializers.CharField(max_length=255)
    postal_code = serializers.CharField(required=False, allow_blank=True, max_length=20)
    is_default = serializers.BooleanField(required=False, default=False)


class ShippingAddressUpdateSerializer(UserCredentialSerializer):
    EDITABLE_FIELDS = (
        "recipient_name",
        "phone",
        "province",
        "city",
        "district",
        "address_line",
        "postal_code",
        "is_default",
    )

    recipient_name = serializers.CharField(required=False, max_length=50)
    phone = serializers.CharField(required=False, max_length=32)
    province = serializers.CharField(required=False, max_length=50)
    city = serializers.CharField(required=False, max_length=50)
    district = serializers.CharField(required=False, allow_blank=True, max_length=50)
    address_line = serializers.CharField(required=False, max_length=255)
    postal_code = serializers.CharField(required=False, allow_blank=True, max_length=20)
    is_default = serializers.BooleanField(required=False)

    def validate(self, attrs):
        attrs = super().validate(attrs)
        if not any(field in attrs for field in self.EDITABLE_FIELDS):
            raise serializers.ValidationError(
                {"detail": "At least one address field must be provided."}
            )
        return attrs
