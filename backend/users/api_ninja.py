import secrets
import uuid
from datetime import timedelta
from typing import Any

from common.ninja_helpers import parse_json_body
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router
from orders.models import Order

from .models import ShippingAddress

router = Router(tags=["users"])
API_RESPONSES = {200: Any, 201: Any, 400: Any, 401: Any, 403: Any, 404: Any}

User = get_user_model()
SCAN_LOGIN_TTL_SECONDS = 180
WECHAT_SCAN_PROVIDER = "wechat"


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
    # Keep backward compatibility for historical cache payloads.
    payload.setdefault("provider", WECHAT_SCAN_PROVIDER)
    payload.setdefault("poll_token", None)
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


def _normalize_scan_provider(raw_provider):
    provider = str(raw_provider or WECHAT_SCAN_PROVIDER).strip().lower()
    return provider or WECHAT_SCAN_PROVIDER


def _validate_wechat_scan_provider(raw_provider):
    provider = _normalize_scan_provider(raw_provider)
    if provider != WECHAT_SCAN_PROVIDER:
        return None, {"provider": ["Only 'wechat' is supported."]}
    return provider, None


def _build_user_profile_response(user):
    order_queryset = Order.objects.filter(email__iexact=user.email)
    latest_order_at = (
        order_queryset.order_by("-created").values_list("created", flat=True).first()
    )
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "date_joined": user.date_joined,
        "last_login": user.last_login,
        "stats": {
            "order_count": order_queryset.count(),
            "paid_order_count": order_queryset.filter(paid=True).count(),
            "latest_order_at": _serialize_dt(latest_order_at),
        },
    }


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


def _authenticate_user(username, current_password):
    user = authenticate(username=username, password=current_password)
    if user is None:
        return None, {"current_password": ["Current password is incorrect."]}
    return user, None


def _serialize_address(address):
    full_address = " ".join(
        segment
        for segment in (
            address.province,
            address.city,
            address.district,
            address.address_line,
        )
        if segment
    )
    return {
        "id": address.id,
        "recipient_name": address.recipient_name,
        "phone": address.phone,
        "province": address.province,
        "city": address.city,
        "district": address.district,
        "address_line": address.address_line,
        "postal_code": address.postal_code,
        "is_default": address.is_default,
        "full_address": full_address,
        "created_at": address.created_at,
        "updated_at": address.updated_at,
    }


@router.post("/register/", response=API_RESPONSES)
def register_user(request):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    username = str(payload.get("username", "")).strip()
    email = str(payload.get("email", "")).strip()
    password = str(payload.get("password", ""))
    first_name = str(payload.get("first_name", "")).strip()
    last_name = str(payload.get("last_name", "")).strip()

    errors = {}
    if not username:
        errors["username"] = ["This field is required."]
    elif User.objects.filter(username__iexact=username).exists():
        errors["username"] = ["Username is already taken."]
    if not email:
        errors["email"] = ["This field is required."]
    elif User.objects.filter(email__iexact=email).exists():
        errors["email"] = ["Email is already registered."]
    if not password:
        errors["password"] = ["This field is required."]
    else:
        try:
            validate_password(password)
        except Exception as exc:  # pragma: no cover  # noqa: BLE001
            errors["password"] = [str(message) for message in exc.messages]

    if errors:
        return 400, errors

    user = User.objects.create_user(
        username=username,
        email=email,
        password=password,
        first_name=first_name,
        last_name=last_name,
    )
    return 201, {
        "message": "User registered successfully.",
        "user": _serialize_auth_user(user),
    }


@router.post("/logout/", response=API_RESPONSES)
def user_logout(request):
    if request.user.is_authenticated:
        username = request.user.username
        logout(request)
        return {"message": "Logout successful.", "username": username}

    logout(request)
    return {"message": "No active login session."}


@router.post("/admin/login/", response=API_RESPONSES)
def admin_login(request):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    username = str(payload.get("username", "")).strip()
    password = str(payload.get("password", ""))
    user = authenticate(username=username, password=password)
    if user is None:
        return 400, {"detail": "Invalid username or password."}
    if not user.is_staff:
        return 403, {"detail": "Admin access required."}

    login(request, user)
    return {"message": "Admin login successful.", "admin": _serialize_admin_user(user)}


@router.get("/admin/status/", response=API_RESPONSES)
def admin_status(request):
    if request.user.is_authenticated and request.user.is_staff:
        return {"authenticated": True, "admin": _serialize_admin_user(request.user)}
    return {"authenticated": False}


@router.post("/admin/logout/", response=API_RESPONSES)
def admin_logout(request):
    logout(request)
    return {"message": "Admin logout successful."}


@router.post("/scan-login/session/", response=API_RESPONSES)
def create_scan_login_session(request):
    payload_in = parse_json_body(request)
    if payload_in is None:
        return 400, {"detail": "Invalid JSON body."}

    provider, provider_error = _validate_wechat_scan_provider(
        payload_in.get("provider")
    )
    if provider_error:
        return 400, provider_error

    session_id = str(uuid.uuid4())
    expires_at = timezone.now() + timedelta(seconds=SCAN_LOGIN_TTL_SECONDS)
    poll_token = secrets.token_urlsafe(24)
    payload = {
        "provider": provider,
        "status": "pending",
        "expires_at": expires_at,
        "confirmed_at": None,
        "consumed_at": None,
        "user_id": None,
        "username": None,
        "login_ticket": None,
        "poll_token": poll_token,
    }
    _save_scan_session(session_id, payload)
    return 201, {
        "session_id": session_id,
        "provider": payload["provider"],
        "status": payload["status"],
        "expires_at": _serialize_dt(expires_at),
        "expires_in": _remaining_seconds(expires_at),
        "poll_token": poll_token,
    }


@router.get("/scan-login/status/{session_id}/", response=API_RESPONSES)
def scan_login_status(request, session_id: str):
    payload = _load_scan_session(session_id)
    if not payload:
        return 404, {"detail": "Scan login session not found."}

    # the ticket is only released to the desktop poller that created the
    # session and holds its poll_token; the mobile page just reads status
    poll_token = str(request.GET.get("poll_token", "") or "")
    expected_token = payload.get("poll_token") or ""
    can_reveal_ticket = bool(poll_token) and bool(expected_token) and secrets.compare_digest(
        poll_token, expected_token
    )

    return {
        "session_id": str(session_id),
        "provider": payload.get("provider", WECHAT_SCAN_PROVIDER),
        "status": payload["status"],
        "expires_at": _serialize_dt(payload["expires_at"]),
        "expires_in": _remaining_seconds(payload["expires_at"]),
        "confirmed_at": _serialize_dt(payload["confirmed_at"]),
        "consumed_at": _serialize_dt(payload["consumed_at"]),
        "username": payload["username"],
        "login_ticket": payload["login_ticket"]
        if can_reveal_ticket and payload["status"] == "confirmed"
        else None,
    }


@router.post("/scan-login/confirm/", response=API_RESPONSES)
def confirm_scan_login(request):
    payload_in = parse_json_body(request)
    if payload_in is None:
        return 400, {"detail": "Invalid JSON body."}

    session_id = str(payload_in.get("session_id", "")).strip()
    provider, provider_error = _validate_wechat_scan_provider(
        payload_in.get("provider")
    )
    if provider_error:
        return 400, provider_error
    username = str(payload_in.get("username", "")).strip()
    password = str(payload_in.get("password", ""))
    payload = _load_scan_session(session_id)
    if not payload:
        return 404, {"detail": "Scan login session not found."}
    if payload.get("provider", WECHAT_SCAN_PROVIDER) != provider:
        return 400, {"detail": "Scan login provider mismatch."}
    if payload["status"] != "pending":
        return 400, {"detail": f"Current session status is '{payload['status']}'."}

    user = authenticate(username=username, password=password)
    if user is None:
        return 400, {"detail": "Invalid username or password."}

    payload["status"] = "confirmed"
    payload["confirmed_at"] = timezone.now()
    payload["user_id"] = user.id
    payload["username"] = user.username
    payload["login_ticket"] = secrets.token_urlsafe(24)
    _save_scan_session(session_id, payload)
    return {
        "message": "WeChat scan confirmed. Return to desktop to complete login.",
        "session_id": session_id,
        "provider": payload["provider"],
        "status": payload["status"],
    }


@router.post("/scan-login/complete/", response=API_RESPONSES)
def complete_scan_login(request):
    payload_in = parse_json_body(request)
    if payload_in is None:
        return 400, {"detail": "Invalid JSON body."}

    session_id = str(payload_in.get("session_id", "")).strip()
    provider, provider_error = _validate_wechat_scan_provider(
        payload_in.get("provider")
    )
    if provider_error:
        return 400, provider_error
    login_ticket = str(payload_in.get("login_ticket", ""))
    payload = _load_scan_session(session_id)
    if not payload:
        return 404, {"detail": "Scan login session not found."}
    if payload.get("provider", WECHAT_SCAN_PROVIDER) != provider:
        return 400, {"detail": "Scan login provider mismatch."}
    if payload["status"] != "confirmed":
        return 400, {"detail": f"Current session status is '{payload['status']}'."}
    if payload["login_ticket"] != login_ticket:
        return 400, {"detail": "Invalid login ticket."}

    try:
        user = User.objects.get(id=payload["user_id"])
    except User.DoesNotExist:
        return 404, {"detail": "User not found."}

    login(request, user)
    payload["status"] = "consumed"
    payload["consumed_at"] = timezone.now()
    payload["login_ticket"] = None
    _save_scan_session(session_id, payload)
    return {
        "message": "WeChat scan login successful.",
        "session_id": session_id,
        "provider": payload["provider"],
        "status": payload["status"],
        "user": _serialize_auth_user(user),
    }


@router.post("/profile/", response=API_RESPONSES)
def profile_detail(request):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    username = str(payload.get("username", "")).strip()
    if not username:
        return 400, {"username": ["This field is required."]}
    try:
        user = User.objects.get(username__iexact=username)
    except User.DoesNotExist:
        return 404, {"detail": "User not found."}

    requester = getattr(request, "user", None)
    if (
        requester is not None
        and requester.is_authenticated
        and (requester.id == user.id or requester.is_staff)
    ):
        return {"user": _build_user_profile_response(user)}

    current_password = str(payload.get("current_password", ""))
    if not current_password:
        return 401, {"detail": "Authentication required."}
    _, auth_error = _authenticate_user(username, current_password)
    if auth_error:
        return 400, auth_error

    return {"user": _build_user_profile_response(user)}


@router.post("/profile/update/", response=API_RESPONSES)
def profile_update(request):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    username = str(payload.get("username", "")).strip()
    current_password = str(payload.get("current_password", ""))
    if not username:
        return 400, {"username": ["This field is required."]}
    if not current_password:
        return 400, {"current_password": ["This field is required."]}

    user, auth_error = _authenticate_user(username, current_password)
    if auth_error:
        return 400, auth_error

    next_email = payload.get("email")
    if next_email is not None:
        next_email = str(next_email).strip()
        if not next_email:
            return 400, {"email": ["This field is required."]}
        if (
            next_email
            and User.objects.filter(email__iexact=next_email)
            .exclude(id=user.id)
            .exists()
        ):
            return 400, {"email": ["Email is already registered by another account."]}
        user.email = next_email

    if "first_name" in payload:
        user.first_name = str(payload.get("first_name") or "")
    if "last_name" in payload:
        user.last_name = str(payload.get("last_name") or "")
    user.save(update_fields=["email", "first_name", "last_name"])

    return {
        "message": "Profile updated successfully.",
        "user": _build_user_profile_response(user),
    }


@router.post("/addresses/list/", response=API_RESPONSES)
def shipping_address_list(request):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    username = str(payload.get("username", "")).strip()
    current_password = str(payload.get("current_password", ""))
    if not username:
        return 400, {"username": ["This field is required."]}
    if not current_password:
        return 400, {"current_password": ["This field is required."]}

    user, auth_error = _authenticate_user(username, current_password)
    if auth_error:
        return 400, auth_error

    queryset = ShippingAddress.objects.filter(user=user)
    return {"addresses": [_serialize_address(item) for item in queryset]}


@router.post("/addresses/", response=API_RESPONSES)
def shipping_address_create(request):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    username = str(payload.get("username", "")).strip()
    current_password = str(payload.get("current_password", ""))
    user, auth_error = _authenticate_user(username, current_password)
    if auth_error:
        return 400, auth_error

    required_fields = ("recipient_name", "phone", "province", "city", "address_line")
    errors = {}
    for field in required_fields:
        value = str(payload.get(field, "")).strip()
        if not value:
            errors[field] = ["This field is required."]
    if errors:
        return 400, errors

    has_address = ShippingAddress.objects.filter(user=user).exists()
    requested_default = bool(payload.get("is_default", False))
    should_be_default = requested_default or not has_address

    address = ShippingAddress.objects.create(
        user=user,
        recipient_name=str(payload["recipient_name"]).strip(),
        phone=str(payload["phone"]).strip(),
        province=str(payload["province"]).strip(),
        city=str(payload["city"]).strip(),
        district=str(payload.get("district", "")).strip(),
        address_line=str(payload["address_line"]).strip(),
        postal_code=str(payload.get("postal_code", "")).strip(),
        is_default=should_be_default,
    )
    if should_be_default:
        _set_default_address(user, address)
    return 201, {
        "message": "Shipping address created successfully.",
        "address": _serialize_address(address),
    }


@router.post("/addresses/{address_id}/update/", response=API_RESPONSES)
def shipping_address_update(request, address_id: int):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    username = str(payload.get("username", "")).strip()
    current_password = str(payload.get("current_password", ""))
    user, auth_error = _authenticate_user(username, current_password)
    if auth_error:
        return 400, auth_error

    address = get_object_or_404(
        ShippingAddress.objects.filter(user=user), id=address_id
    )

    editable_fields = (
        "recipient_name",
        "phone",
        "province",
        "city",
        "district",
        "address_line",
        "postal_code",
        "is_default",
    )
    if not any(field in payload for field in editable_fields):
        return 400, {"detail": "At least one address field must be provided."}

    next_default = payload.get("is_default")
    if next_default is False and address.is_default:
        return 400, {
            "detail": (
                "Default address cannot be unset directly. "
                "Set another address as default instead."
            )
        }

    update_fields = []
    for field in editable_fields:
        if field not in payload or field == "is_default":
            continue
        value = str(payload.get(field) or "")
        if field in {"recipient_name", "phone", "province", "city", "address_line"}:
            value = value.strip()
        if getattr(address, field) != value:
            setattr(address, field, value)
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

    return {
        "message": "Shipping address updated successfully.",
        "address": _serialize_address(address),
    }


@router.post("/addresses/{address_id}/delete/", response=API_RESPONSES)
def shipping_address_delete(request, address_id: int):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    username = str(payload.get("username", "")).strip()
    current_password = str(payload.get("current_password", ""))
    user, auth_error = _authenticate_user(username, current_password)
    if auth_error:
        return 400, auth_error

    address = get_object_or_404(
        ShippingAddress.objects.filter(user=user), id=address_id
    )
    was_default = address.is_default
    address.delete()
    if was_default:
        _ensure_default_address_exists(user)
    return {"message": "Shipping address deleted successfully."}


@router.post("/addresses/{address_id}/default/", response=API_RESPONSES)
def shipping_address_set_default(request, address_id: int):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    username = str(payload.get("username", "")).strip()
    current_password = str(payload.get("current_password", ""))
    user, auth_error = _authenticate_user(username, current_password)
    if auth_error:
        return 400, auth_error

    address = get_object_or_404(
        ShippingAddress.objects.filter(user=user), id=address_id
    )
    _set_default_address(user, address)
    return {
        "message": "Default address updated successfully.",
        "address": _serialize_address(address),
    }
