import secrets
import uuid
from datetime import timedelta

from django.contrib.auth import authenticate, get_user_model, login
from django.core.cache import cache
from django.utils import timezone
from orders.models import Order
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .serializers import (
    ScanLoginCompleteSerializer,
    ScanLoginConfirmSerializer,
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


@api_view(["POST"])
@permission_classes([AllowAny])
def register_user(request):
    serializer = UserRegistrationSerializer(data=request.data)
    if serializer.is_valid():
        user = serializer.save()
        return Response(
            {
                "message": "User registered successfully.",
                "user": {
                    "id": user.id,
                    "username": user.username,
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                },
            },
            status=status.HTTP_201_CREATED,
        )
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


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
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
            },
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

    return Response({"user": _build_user_profile_response(user)}, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def profile_update(request):
    serializer = UserProfileUpdateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    user = serializer.validated_data["user"]
    updated_fields = []

    if "email" in serializer.validated_data and user.email != serializer.validated_data["email"]:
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
