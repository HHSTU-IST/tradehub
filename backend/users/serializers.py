from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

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
