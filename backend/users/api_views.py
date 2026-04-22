import secrets
import uuid
from datetime import timedelta

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from django.utils import timezone
from orders.models import Order
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import ShippingAddress
from .serializers import (
    AddressListQuerySerializer,
    AdminLoginSerializer,
    ScanLoginCompleteSerializer,
    ScanLoginConfirmSerializer,
    ShippingAddressCreateSerializer,
    ShippingAddressSerializer,
    ShippingAddressUpdateSerializer,
    UserCredentialSerializer,
    UserProfileQuerySerializer,
    UserProfileSerializer,
    UserProfileUpdateSerializer,
    UserRegistrationSerializer,
)

User = get_user_model()

SCAN_LOGIN_TTL_SECONDS = 180


def _session_cache_key(session_id: str) -> str:
    return f"scan_login_session:{session_id}"


def _serialize_dt(value):
    if value is None:
        return None
    return value.isoformat()


def _remaining_seconds(expires_at):
    now = timezone.now()
    remaining = int((expires_at - now).total_seconds())
    return max(remaining, 0)


def _load_scan_session(session_id):
    key = _session_cache_key(str(session_id))
    payload = cache.get(key)
    if not payload:
        return None
    expires_at = payload["expires_at"]
    if timezone.now() >= expires_at and payload["status"] in {"pending", "confirmed"}:
        payload["status"] = "expired"
        payload["login_ticket"] = None
        cache.set(key, payload, 60)
    return payload


def _save_scan_session(session_id, payload):
    ttl = _remaining_seconds(payload["expires_at"])
    cache.set(_session_cache_key(str(session_id)), payload, ttl if ttl > 0 else 60)


def _serialize_auth_user(user):
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
    }


def _serialize_admin_user(user):
    payload = _serialize_auth_user(user)
    payload["is_staff"] = user.is_staff
    payload["is_superuser"] = user.is_superuser
    return payload


@api_view(["POST"])
@permission_classes([AllowAny])
def register_user(request):
    serializer = UserRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        return Response(
            {
                "message": "User registered successfully.",
                "user": _serialize_auth_user(user),
            },
            status=status.HTTP_201_CREATED,
        )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
@permission_classes([AllowAny])
def admin_login(request):
    serializer = AdminLoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = authenticate(
        username=serializer.validated_data["username"],
        password=serializer.validated_data["password"],
    )
    if user is None:
        return Response(
            {"detail": "Invalid username or password."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if not user.is_staff:
        return Response(
            {"detail": "Admin access required."}, status=status.HTTP_403_FORBIDDEN
        )

    login(request, user)
    return Response(
        {"message": "Admin login successful.", "admin": _serialize_admin_user(user)},
        status=status.HTTP_200_OK,
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def admin_status(request):
    if request.user.is_authenticated and request.user.is_staff:
        return Response(
            {"authenticated": True, "admin": _serialize_admin_user(request.user)},
            status=status.HTTP_200_OK,
        )
    return Response({"authenticated": False}, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def admin_logout(request):
    logout(request)
    return Response({"message": "Admin logout successful."}, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def user_logout(request):
    if request.user.is_authenticated:
        username = request.user.username
        logout(request)
        return Response(
            {"message": "Logout successful.", "username": username},
            status=status.HTTP_200_OK,
        )

    logout(request)
    return Response(
        {"message": "No active login session."},
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def create_scan_login_session(request):
    session_id = str(uuid.uuid4())
    expires_at = timezone.now() + timedelta(seconds=SCAN_LOGIN_TTL_SECONDS)
    payload = {
        "status": "pending",
        "expires_at": expires_at,
        "confirmed_at": None,
        "consumed_at": None,
        "user_id": None,
        "username": None,
        "login_ticket": None,
    }
    _save_scan_session(session_id, payload)

    return Response(
        {
            "session_id": session_id,
            "status": payload["status"],
            "expires_at": _serialize_dt(expires_at),
            "expires_in": _remaining_seconds(expires_at),
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def scan_login_status(request, session_id):
    payload = _load_scan_session(session_id)
    if not payload:
        return Response({"detail": "Scan login session not found."}, status=404)

    return Response(
        {
            "session_id": str(session_id),
            "status": payload["status"],
            "expires_at": _serialize_dt(payload["expires_at"]),
            "expires_in": _remaining_seconds(payload["expires_at"]),
            "confirmed_at": _serialize_dt(payload["confirmed_at"]),
            "consumed_at": _serialize_dt(payload["consumed_at"]),
            "username": payload["username"],
            "login_ticket": payload["login_ticket"]
            if payload["status"] == "confirmed"
            else None,
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def confirm_scan_login(request):
    serializer = ScanLoginConfirmSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    session_id = str(serializer.validated_data["session_id"])
    payload = _load_scan_session(session_id)
    if not payload:
        return Response({"detail": "Scan login session not found."}, status=404)

    if payload["status"] != "pending":
        return Response(
            {"detail": f"Current session status is '{payload['status']}'."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    user = authenticate(
        username=serializer.validated_data["username"],
        password=serializer.validated_data["password"],
    )
    if user is None:
        return Response(
            {"detail": "Invalid username or password."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    payload["status"] = "confirmed"
    payload["confirmed_at"] = timezone.now()
    payload["user_id"] = user.id
    payload["username"] = user.username
    payload["login_ticket"] = secrets.token_urlsafe(24)
    _save_scan_session(session_id, payload)

    return Response(
        {
            "message": "Scan confirmed. Return to desktop to complete login.",
            "session_id": session_id,
            "status": payload["status"],
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def complete_scan_login(request):
    serializer = ScanLoginCompleteSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    session_id = str(serializer.validated_data["session_id"])
    payload = _load_scan_session(session_id)
    if not payload:
        return Response({"detail": "Scan login session not found."}, status=404)

    if payload["status"] != "confirmed":
        return Response(
            {"detail": f"Current session status is '{payload['status']}'."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    if payload["login_ticket"] != serializer.validated_data["login_ticket"]:
        return Response(
            {"detail": "Invalid login ticket."}, status=status.HTTP_400_BAD_REQUEST
        )

    try:
        user = User.objects.get(id=payload["user_id"])
    except User.DoesNotExist:
        return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

    login(request, user)
    payload["status"] = "consumed"
    payload["consumed_at"] = timezone.now()
    payload["login_ticket"] = None
    _save_scan_session(session_id, payload)

    return Response(
        {
            "message": "Scan login successful.",
            "session_id": session_id,
            "status": payload["status"],
            "user": _serialize_auth_user(user),
        }
    )


def _build_user_profile_response(user):
    order_queryset = Order.objects.filter(email__iexact=user.email)
    latest_order_at = (
        order_queryset.order_by("-created").values_list("created", flat=True).first()
    )
    profile = UserProfileSerializer(user).data
    profile["stats"] = {
        "order_count": order_queryset.count(),
        "paid_order_count": order_queryset.filter(paid=True).count(),
        "latest_order_at": _serialize_dt(latest_order_at),
    }
    return profile


def _set_default_address(user, address):
    ShippingAddress.objects.filter(user=user).exclude(id=address.id).update(
        is_default=False
    )
    if not address.is_default:
        address.is_default = True
        address.save(update_fields=["is_default"])


def _ensure_default_address_exists(user):
    has_default = ShippingAddress.objects.filter(user=user, is_default=True).exists()
    if has_default:
        return

    fallback_address = (
        ShippingAddress.objects.filter(user=user).order_by("-updated_at", "-id").first()
    )
    if fallback_address is not None:
        fallback_address.is_default = True
        fallback_address.save(update_fields=["is_default"])


@api_view(["POST"])
@permission_classes([AllowAny])
def profile_detail(request):
    serializer = UserProfileQuerySerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    username = serializer.validated_data["username"]
    try:
        user = User.objects.get(username__iexact=username)
    except User.DoesNotExist:
        return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

    return Response(
        {"user": _build_user_profile_response(user)}, status=status.HTTP_200_OK
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def profile_update(request):
    serializer = UserProfileUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = serializer.validated_data["user"]
    updated_fields = []

    if (
        "email" in serializer.validated_data
        and user.email != serializer.validated_data["email"]
    ):
        user.email = serializer.validated_data["email"]
        updated_fields.append("email")
    if (
        "first_name" in serializer.validated_data
        and user.first_name != serializer.validated_data["first_name"]
    ):
        user.first_name = serializer.validated_data["first_name"]
        updated_fields.append("first_name")
    if (
        "last_name" in serializer.validated_data
        and user.last_name != serializer.validated_data["last_name"]
    ):
        user.last_name = serializer.validated_data["last_name"]
        updated_fields.append("last_name")

    if updated_fields:
        user.save(update_fields=updated_fields)

    return Response(
        {
            "message": "Profile updated successfully.",
            "user": _build_user_profile_response(user),
        },
        status=status.HTTP_200_OK,
    )


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def shipping_address_list_create(request):
    if request.method == "GET":
        query_serializer = AddressListQuerySerializer(data=request.query_params)
        query_serializer.is_valid(raise_exception=True)

        username = query_serializer.validated_data["username"]
        try:
            user = User.objects.get(username__iexact=username)
        except User.DoesNotExist:
            return Response(
                {"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND
            )

        queryset = ShippingAddress.objects.filter(user=user)
        result = ShippingAddressSerializer(queryset, many=True)
        return Response({"addresses": result.data}, status=status.HTTP_200_OK)

    serializer = ShippingAddressCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = serializer.validated_data["user"]
    has_address = ShippingAddress.objects.filter(user=user).exists()
    should_be_default = serializer.validated_data["is_default"] or not has_address

    address = ShippingAddress.objects.create(
        user=user,
        recipient_name=serializer.validated_data["recipient_name"],
        phone=serializer.validated_data["phone"],
        province=serializer.validated_data["province"],
        city=serializer.validated_data["city"],
        district=serializer.validated_data.get("district", ""),
        address_line=serializer.validated_data["address_line"],
        postal_code=serializer.validated_data.get("postal_code", ""),
        is_default=should_be_default,
    )
    if should_be_default:
        _set_default_address(user, address)

    result = ShippingAddressSerializer(address)
    return Response(
        {"message": "Shipping address created successfully.", "address": result.data},
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def shipping_address_update(request, address_id):
    serializer = ShippingAddressUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = serializer.validated_data["user"]
    address = get_object_or_404(
        ShippingAddress.objects.filter(user=user), id=address_id
    )
    next_default = serializer.validated_data.get("is_default")
    if next_default is False and address.is_default:
        return Response(
            {
                "detail": (
                    "Default address cannot be unset directly. "
                    "Set another address as default instead."
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    update_fields = []
    editable_fields = ShippingAddressUpdateSerializer.EDITABLE_FIELDS
    for field in editable_fields:
        if field not in serializer.validated_data or field == "is_default":
            continue

        next_value = serializer.validated_data[field]
        if getattr(address, field) != next_value:
            setattr(address, field, next_value)
            update_fields.append(field)

    if next_default and not address.is_default:
        address.is_default = True
        update_fields.append("is_default")

    if update_fields:
        address.save(update_fields=update_fields)

    if next_default:
        _set_default_address(user, address)
    else:
        _ensure_default_address_exists(user)

    result = ShippingAddressSerializer(address)
    return Response(
        {"message": "Shipping address updated successfully.", "address": result.data},
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def shipping_address_delete(request, address_id):
    serializer = UserCredentialSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = serializer.validated_data["user"]
    address = get_object_or_404(
        ShippingAddress.objects.filter(user=user), id=address_id
    )
    was_default = address.is_default
    address.delete()
    if was_default:
        _ensure_default_address_exists(user)

    return Response(
        {"message": "Shipping address deleted successfully."}, status=status.HTTP_200_OK
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def shipping_address_set_default(request, address_id):
    serializer = UserCredentialSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = serializer.validated_data["user"]
    address = get_object_or_404(
        ShippingAddress.objects.filter(user=user), id=address_id
    )
    _set_default_address(user, address)

    result = ShippingAddressSerializer(address)
    return Response(
        {"message": "Default address updated successfully.", "address": result.data},
        status=status.HTTP_200_OK,
    )
