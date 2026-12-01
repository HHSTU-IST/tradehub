"""Order API.

Ownership model (stopgap): orders are keyed only by email, so unauthenticated
readers must echo the order email back as an "ownership proof" (see
_order_access_error, which returns a uniform 404 so order ids stay
non-enumerable). This is deliberately NOT a real security boundary -- anyone
who knows an email plus an order id can read that order. The durable fix is an
Order.user foreign key with authenticated, per-user scoping (roadmap step 3).
Until then treat these endpoints as bearer-email protected, not access
controlled.
"""

from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import uuid4

from cart.cart import Cart
from common.ninja_helpers import parse_decimal, parse_json_body
from django.core.cache import cache
from django.db import transaction
from django.db.models import F
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from ninja import Router

from .models import (
    Coupon,
    Order,
    OrderItem,
    OrderStatusHistory,
    ReturnRequest,
    ReturnStatusHistory,
)

router = Router(tags=["orders"])
API_RESPONSES = {200: Any, 201: Any, 400: Any, 401: Any, 403: Any, 404: Any}

ORDER_DETAIL_QUERYSET = Order.objects.prefetch_related(
    "items__product", "status_history", "return_requests__status_history"
)
RETURN_DETAIL_QUERYSET = ReturnRequest.objects.select_related("order").prefetch_related(
    "status_history"
)
WECHAT_PAY_CACHE_PREFIX = "orders:wechat-pay"
WECHAT_PAY_TTL_SECONDS = 15 * 60
REFUND_CACHE_PREFIX = "orders:refund"
REFUND_TTL_SECONDS = 60 * 60


def _status_label(choices, value):
    return dict(choices).get(value, value)


def _order_item_to_dict(item):
    return {
        "id": item.id,
        "product_id": item.product_id,
        "product_name": item.product.name,
        "price": str(item.price),
        "quantity": item.quantity,
        "total_price": float(item.get_cost()),
    }


def _order_status_history_to_dict(entry):
    return {
        "id": entry.id,
        "status": entry.status,
        "status_display": _status_label(Order.STATUS_CHOICES, entry.status),
        "note": entry.note,
        "created": entry.created,
    }


def _return_status_history_to_dict(entry):
    return {
        "id": entry.id,
        "status": entry.status,
        "status_display": _status_label(ReturnRequest.STATUS_CHOICES, entry.status),
        "note": entry.note,
        "created": entry.created,
    }


def _return_request_to_dict(return_request):
    return {
        "id": return_request.id,
        "order_id": return_request.order_id,
        "reason": return_request.reason,
        "details": return_request.details,
        "status": return_request.status,
        "status_display": _status_label(ReturnRequest.STATUS_CHOICES, return_request.status),
        "status_note": return_request.status_note,
        "requested_at": return_request.requested_at,
        "updated": return_request.updated,
        "available_next_statuses": [
            {"value": value, "label": _status_label(ReturnRequest.STATUS_CHOICES, value)}
            for value in return_request.get_available_next_statuses()
        ],
        "status_history": [
            _return_status_history_to_dict(entry)
            for entry in return_request.status_history.all()
        ],
    }


def _order_to_dict(order):
    return {
        "id": order.id,
        "first_name": order.first_name,
        "last_name": order.last_name,
        "email": order.email,
        "address": order.address,
        "postal_code": order.postal_code,
        "city": order.city,
        "status": order.status,
        "status_display": _status_label(Order.STATUS_CHOICES, order.status),
        "status_note": order.status_note,
        "available_next_statuses": [
            {"value": value, "label": _status_label(Order.STATUS_CHOICES, value)}
            for value in order.get_available_next_statuses()
        ],
        "paid": order.paid,
        "created": order.created,
        "updated": order.updated,
        "items": [_order_item_to_dict(item) for item in order.items.all()],
        "status_history": [
            _order_status_history_to_dict(entry) for entry in order.status_history.all()
        ],
        "return_requests": [
            _return_request_to_dict(item) for item in order.return_requests.all()
        ],
        "subtotal_cost": float(order.get_subtotal_cost()),
        "discount_amount": float(order.discount_amount),
        "coupon_code": order.coupon_code,
        "total_cost": float(order.get_total_cost()),
    }


def _coupon_to_dict(coupon):
    return {
        "id": coupon.id,
        "code": coupon.code,
        "discount_type": coupon.discount_type,
        "discount_value": str(coupon.discount_value),
        "min_order_amount": str(coupon.min_order_amount),
        "active": coupon.active,
        "valid_from": coupon.valid_from,
        "valid_to": coupon.valid_to,
        "usage_limit": coupon.usage_limit,
        "used_count": coupon.used_count,
        "created": coupon.created,
        "updated": coupon.updated,
    }


def _require_admin(request):
    if not request.user.is_authenticated:
        return 401, {"detail": "Authentication required."}
    if not request.user.is_staff:
        return 403, {"detail": "Admin access required."}
    return None


def _is_admin(request):
    user = getattr(request, "user", None)
    return bool(user is not None and user.is_authenticated and user.is_staff)


def _email_proof(request, payload=None):
    source = payload if payload is not None else request.GET
    return str(source.get("email", "") or "").strip()


def _order_access_error(request, order, email_proof):
    """Gate order-scoped resources.

    Admin sessions have full access. Everyone else must echo back the order
    email as an ownership proof. This is a stopgap until Order gains a real
    user FK. To keep order ids non-enumerable every rejected non-admin case
    (missing proof or mismatched proof) returns the same 404 body the default
    Http404 handler emits -- "Not Found" -- so a present-but-unproven id is
    byte-identical to a nonexistent id (callers already 404 on a missing id
    before reaching this guard).
    """
    if _is_admin(request):
        return None
    if not email_proof or order.email.lower() != email_proof.lower():
        return 404, {"detail": "Not Found"}
    return None


def _evaluate_coupon(code, amount):
    normalized_code = code.strip().upper()
    if not normalized_code:
        return None, Decimal("0.00"), "Coupon code is required."

    try:
        coupon = Coupon.objects.get(code__iexact=normalized_code)
    except Coupon.DoesNotExist:
        return None, Decimal("0.00"), "Coupon not found."

    if not coupon.active:
        return None, Decimal("0.00"), "Coupon is inactive."

    now = timezone.now()
    if coupon.valid_from and coupon.valid_from > now:
        return None, Decimal("0.00"), "Coupon is not active yet."
    if coupon.valid_to and coupon.valid_to < now:
        return None, Decimal("0.00"), "Coupon has expired."

    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        return None, Decimal("0.00"), "Coupon usage limit has been reached."

    if amount < coupon.min_order_amount:
        return (
            None,
            Decimal("0.00"),
            f"Order amount must be at least {coupon.min_order_amount} to use this coupon.",
        )

    discount_amount = coupon.get_discount_amount(amount)
    if discount_amount <= Decimal("0.00"):
        return None, Decimal("0.00"), "Coupon discount amount is invalid."
    return coupon, discount_amount, ""


def _wechat_pay_cache_key(order_id):
    return f"{WECHAT_PAY_CACHE_PREFIX}:{order_id}"


def _refund_cache_key(order_id):
    return f"{REFUND_CACHE_PREFIX}:{order_id}"


def _serialize_wechat_payment(order, payment_session):
    return {
        "order_id": order.id,
        "payment_method": "wechat_pay",
        "status": payment_session.get("status", "pending"),
        "order_status": order.status,
        "out_trade_no": payment_session.get("out_trade_no", ""),
        "prepay_id": payment_session.get("prepay_id", ""),
        "code_url": payment_session.get("code_url", ""),
        "amount": payment_session.get("amount", float(order.get_total_cost())),
        "currency": payment_session.get("currency", "CNY"),
        "created_at": payment_session.get("created_at"),
        "expires_at": payment_session.get("expires_at"),
        "paid_at": payment_session.get("paid_at"),
        "refunded_at": payment_session.get("refunded_at"),
        "out_refund_no": payment_session.get("out_refund_no", ""),
    }


def _serialize_refund(order, refund_session):
    return {
        "order_id": order.id,
        "payment_method": "wechat_pay",
        "status": refund_session.get("status", "pending"),
        "order_status": order.status,
        "out_trade_no": refund_session.get("out_trade_no", ""),
        "out_refund_no": refund_session.get("out_refund_no", ""),
        "amount": refund_session.get("amount", float(order.get_total_cost())),
        "currency": refund_session.get("currency", "CNY"),
        "reason": refund_session.get("reason", ""),
        "created_at": refund_session.get("created_at"),
        "expires_at": refund_session.get("expires_at"),
        "refunded_at": refund_session.get("refunded_at"),
    }


def _parse_optional_datetime(value):
    if value in (None, ""):
        return None, None
    if not isinstance(value, str):
        return None, "Datetime must be a string."

    parsed = parse_datetime(value)
    if parsed is None:
        return None, "Datetime has wrong format."
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed, None


def _validate_coupon_payload(payload, *, partial=False, instance=None):
    errors = {}
    data = {}

    def has_field(name):
        return name in payload

    if has_field("code") or not partial:
        code = str(payload.get("code", "")).strip().upper()
        if not code:
            errors["code"] = ["This field is required."]
        else:
            queryset = Coupon.objects.filter(code__iexact=code)
            if instance is not None:
                queryset = queryset.exclude(id=instance.id)
            if queryset.exists():
                errors["code"] = ["Coupon code already exists."]
            data["code"] = code

    if has_field("discount_type") or not partial:
        discount_type = payload.get("discount_type")
        if discount_type not in {
            Coupon.DISCOUNT_TYPE_PERCENT,
            Coupon.DISCOUNT_TYPE_FIXED,
        }:
            errors["discount_type"] = ["Invalid discount type."]
        else:
            data["discount_type"] = discount_type

    if has_field("discount_value") or not partial:
        discount_value = parse_decimal(payload.get("discount_value"))
        if discount_value is None:
            errors["discount_value"] = ["A valid decimal is required."]
        elif discount_value <= Decimal("0.00"):
            errors["discount_value"] = ["Ensure this value is greater than 0."]
        else:
            data["discount_value"] = discount_value

    if has_field("min_order_amount") or not partial:
        min_order_amount = parse_decimal(payload.get("min_order_amount", "0.00"))
        if min_order_amount is None:
            errors["min_order_amount"] = ["A valid decimal is required."]
        elif min_order_amount < Decimal("0.00"):
            errors["min_order_amount"] = [
                "Ensure this value is greater than or equal to 0."
            ]
        else:
            data["min_order_amount"] = min_order_amount

    if has_field("active") or not partial:
        active = payload.get("active", True)
        if not isinstance(active, bool):
            errors["active"] = ["A valid boolean is required."]
        else:
            data["active"] = active

    if has_field("usage_limit") or not partial:
        usage_limit = payload.get("usage_limit")
        if usage_limit in ("", None):
            data["usage_limit"] = None
        else:
            try:
                usage_limit = int(usage_limit)
            except (TypeError, ValueError):
                errors["usage_limit"] = ["A valid integer is required."]
            else:
                if usage_limit <= 0:
                    errors["usage_limit"] = ["Ensure this value is greater than 0."]
                else:
                    data["usage_limit"] = usage_limit

    if has_field("valid_from") or not partial:
        valid_from, error = _parse_optional_datetime(payload.get("valid_from"))
        if error:
            errors["valid_from"] = [error]
        else:
            data["valid_from"] = valid_from

    if has_field("valid_to") or not partial:
        valid_to, error = _parse_optional_datetime(payload.get("valid_to"))
        if error:
            errors["valid_to"] = [error]
        else:
            data["valid_to"] = valid_to

    discount_type = data.get(
        "discount_type", instance.discount_type if instance is not None else None
    )
    discount_value = data.get(
        "discount_value", instance.discount_value if instance is not None else None
    )
    if (
        discount_type == Coupon.DISCOUNT_TYPE_PERCENT
        and discount_value is not None
        and discount_value > Decimal("100.00")
    ):
        errors["discount_value"] = ["Percent discount cannot exceed 100."]

    valid_from = data.get("valid_from", instance.valid_from if instance is not None else None)
    valid_to = data.get("valid_to", instance.valid_to if instance is not None else None)
    if valid_from and valid_to and valid_from >= valid_to:
        errors["valid_to"] = ["valid_to must be later than valid_from."]

    if errors:
        return None, errors
    return data, None


@router.get("/coupons/", response=API_RESPONSES)
def coupon_list(request):
    queryset = Coupon.objects.all()
    if not (request.user.is_authenticated and request.user.is_staff):
        queryset = queryset.filter(active=True)
    return [_coupon_to_dict(coupon) for coupon in queryset]


@router.post("/coupons/create/", response=API_RESPONSES)
def coupon_create(request):
    auth_error = _require_admin(request)
    if auth_error:
        return auth_error

    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    data, errors = _validate_coupon_payload(payload, partial=False)
    if errors:
        return 400, errors

    coupon = Coupon.objects.create(**data)
    return 201, _coupon_to_dict(coupon)


@router.post("/coupons/{coupon_id}/update/", response=API_RESPONSES)
def coupon_update(request, coupon_id: int):
    auth_error = _require_admin(request)
    if auth_error:
        return auth_error

    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    coupon = get_object_or_404(Coupon.objects.all(), id=coupon_id)
    data, errors = _validate_coupon_payload(payload, partial=True, instance=coupon)
    if errors:
        return 400, errors

    for key, value in data.items():
        setattr(coupon, key, value)
    if data:
        update_fields = [*list(data.keys()), "updated"]
        coupon.save(update_fields=update_fields)
    return _coupon_to_dict(coupon)


@router.post("/coupons/validate/", response=API_RESPONSES)
def coupon_validate(request):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    code = str(payload.get("code", ""))
    amount = parse_decimal(payload.get("amount"))
    if not code.strip():
        return 400, {"valid": False, "detail": "Coupon code is required."}
    if amount is None or amount <= Decimal("0.00"):
        return 400, {"amount": ["Ensure this value is greater than 0."]}

    coupon, discount_amount, error_message = _evaluate_coupon(code, amount)
    if coupon is None:
        return 400, {"valid": False, "detail": error_message}

    final_amount = amount - discount_amount
    final_amount = max(final_amount, Decimal("0.00"))
    return {
        "valid": True,
        "coupon": _coupon_to_dict(coupon),
        "discount_amount": float(discount_amount),
        "final_amount": float(final_amount),
    }


@router.post("/create/", response=API_RESPONSES)
def order_create(request):
    cart = Cart(request)

    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    required_fields = ("first_name", "last_name", "email", "address", "postal_code", "city")
    errors = {}
    cleaned = {}
    for field in required_fields:
        value = str(payload.get(field, "")).strip()
        if not value:
            errors[field] = ["This field is required."]
        else:
            cleaned[field] = value
    if errors:
        return 400, errors

    # materializing the cart purges entries whose product was deleted,
    # so totals and item rows are built from live data only
    cart_items = list(cart)
    if not cart_items:
        return 400, {"detail": "Cart is empty."}

    unavailable = [
        str(item["product"].name) for item in cart_items if not item["product"].available
    ]
    if unavailable:
        return 400, {
            "detail": f"Products are no longer available: {', '.join(unavailable)}.",
        }

    coupon_code = str(payload.get("coupon_code", "")).strip()
    order_total = cart.get_total_price()
    coupon = None
    discount_amount = Decimal("0.00")
    if coupon_code:
        coupon, discount_amount, error_message = _evaluate_coupon(coupon_code, order_total)
        if coupon is None:
            return 400, {"detail": error_message}

    with transaction.atomic():
        reserved_coupon = None
        if coupon is not None:
            if coupon.usage_limit is not None:
                # Atomic compare-and-increment. We avoid SELECT ... FOR UPDATE
                # because backends such as SQLite (the default) silently ignore
                # it (features.has_select_for_update is False), letting two
                # concurrent orders oversell the coupon. A single conditional
                # UPDATE enforces used_count < usage_limit at write time on
                # every backend; zero affected rows means it was already spent.
                reserved = (
                    Coupon.objects.filter(
                        id=coupon.id, used_count__lt=F("usage_limit")
                    ).update(used_count=F("used_count") + 1, updated=timezone.now())
                )
                if reserved == 0:
                    return 400, {"detail": "Coupon usage limit has been reached."}
            else:
                Coupon.objects.filter(id=coupon.id).update(
                    used_count=F("used_count") + 1, updated=timezone.now()
                )
            reserved_coupon = coupon

        order = Order.objects.create(
            **cleaned,
            coupon=reserved_coupon,
            coupon_code=reserved_coupon.code if reserved_coupon else "",
            discount_amount=discount_amount,
        )
        OrderStatusHistory.objects.create(
            order=order, status=order.status, note="Order created"
        )

        order_items = [
            OrderItem(
                order=order,
                product=item["product"],
                price=item["price"],
                quantity=item["quantity"],
            )
            for item in cart_items
        ]
        OrderItem.objects.bulk_create(order_items)

    cart.clear()
    order = get_object_or_404(ORDER_DETAIL_QUERYSET, id=order.id)
    return 201, _order_to_dict(order)


@router.get("/", response=API_RESPONSES)
def order_list(request):
    queryset = ORDER_DETAIL_QUERYSET.all()
    email = request.GET.get("email", "").strip()
    if _is_admin(request):
        if email:
            queryset = queryset.filter(email__iexact=email)
        return [_order_to_dict(order) for order in queryset]
    if not email:
        return 400, {"email": ["This field is required unless you are an admin."]}
    queryset = queryset.filter(email__iexact=email)
    return [_order_to_dict(order) for order in queryset]


@router.get("/{order_id}/tracking/", response=API_RESPONSES)
def order_tracking(request, order_id: int):
    order = get_object_or_404(ORDER_DETAIL_QUERYSET, id=order_id)
    access_error = _order_access_error(request, order, _email_proof(request))
    if access_error:
        return access_error
    return _order_to_dict(order)


@router.post("/{order_id}/status/", response=API_RESPONSES)
def order_update_status(request, order_id: int):
    auth_error = _require_admin(request)
    if auth_error:
        return auth_error

    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    order = get_object_or_404(Order.objects.all(), id=order_id)
    new_status = payload.get("status")
    note = str(payload.get("note", ""))
    valid_statuses = {value for value, _ in Order.STATUS_CHOICES}
    if new_status not in valid_statuses:
        return 400, {"status": ["This field is required."]}
    if new_status != order.status and not order.can_transition_to(new_status):
        next_labels = ", ".join(
            _status_label(Order.STATUS_CHOICES, value)
            for value in order.get_available_next_statuses()
        )
        return 400, {
            "status": (
                f"Invalid status transition from '{order.get_status_display()}'. "
                f"Next allowed statuses: {next_labels or 'none'}."
            )
        }

    has_changed = False
    if order.status != new_status:
        order.status = new_status
        has_changed = True
    if order.status_note != note:
        order.status_note = note
        has_changed = True

    next_paid = order.status in Order.PAID_STATUSES
    if order.paid != next_paid:
        order.paid = next_paid
        has_changed = True

    if has_changed:
        order.save(update_fields=["status", "status_note", "paid", "updated"])
        OrderStatusHistory.objects.create(order=order, status=order.status, note=note)

    refreshed = get_object_or_404(ORDER_DETAIL_QUERYSET, id=order_id)
    return _order_to_dict(refreshed)


@router.get("/{order_id}/returns/", response=API_RESPONSES)
def order_returns_list(request, order_id: int):
    order = get_object_or_404(ORDER_DETAIL_QUERYSET, id=order_id)
    access_error = _order_access_error(request, order, _email_proof(request))
    if access_error:
        return access_error
    return [_return_request_to_dict(item) for item in order.return_requests.all()]


@router.post("/{order_id}/returns/", response=API_RESPONSES)
def order_returns_create(request, order_id: int):
    order = get_object_or_404(ORDER_DETAIL_QUERYSET, id=order_id)

    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    access_error = _order_access_error(request, order, _email_proof(request, payload))
    if access_error:
        return access_error

    if order.status != Order.STATUS_DELIVERED:
        return 400, {"detail": "Returns can only be requested for delivered orders."}

    has_active_return = order.return_requests.filter(
        status__in=ReturnRequest.ACTIVE_STATUSES
    ).exists()
    if has_active_return:
        return 400, {"detail": "There is already an active return request for this order."}

    reason = str(payload.get("reason", "")).strip()
    details = str(payload.get("details", "")).strip()
    if not reason:
        return 400, {"reason": ["This field is required."]}

    return_request = ReturnRequest.objects.create(
        order=order,
        reason=reason,
        details=details,
        status=ReturnRequest.STATUS_REQUESTED,
        status_note="Return requested",
    )
    ReturnStatusHistory.objects.create(
        return_request=return_request,
        status=return_request.status,
        note=return_request.reason,
    )
    return 201, _return_request_to_dict(return_request)


@router.get("/returns/", response=API_RESPONSES)
def return_list(request):
    queryset = RETURN_DETAIL_QUERYSET.all()
    email = request.GET.get("email", "").strip()
    if _is_admin(request):
        if email:
            queryset = queryset.filter(order__email__iexact=email)
    else:
        if not email:
            return 400, {"email": ["This field is required unless you are an admin."]}
        queryset = queryset.filter(order__email__iexact=email)
    order_id = request.GET.get("order_id")
    if order_id:
        queryset = queryset.filter(order_id=order_id)
    return [_return_request_to_dict(item) for item in queryset]


@router.get("/returns/{return_id}/", response=API_RESPONSES)
def return_detail(request, return_id: int):
    item = get_object_or_404(RETURN_DETAIL_QUERYSET, id=return_id)
    access_error = _order_access_error(request, item.order, _email_proof(request))
    if access_error:
        return access_error
    return _return_request_to_dict(item)


@router.get("/{order_id}/", response=API_RESPONSES)
def order_detail(request, order_id: int):
    order = get_object_or_404(ORDER_DETAIL_QUERYSET, id=order_id)
    access_error = _order_access_error(request, order, _email_proof(request))
    if access_error:
        return access_error
    return _order_to_dict(order)


@router.post("/returns/{return_id}/status/", response=API_RESPONSES)
def return_update_status(request, return_id: int):
    auth_error = _require_admin(request)
    if auth_error:
        return auth_error

    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    return_request = get_object_or_404(
        ReturnRequest.objects.select_related("order"), id=return_id
    )
    new_status = payload.get("status")
    note = str(payload.get("note", ""))
    valid_statuses = {value for value, _ in ReturnRequest.STATUS_CHOICES}
    if new_status not in valid_statuses:
        return 400, {"status": ["This field is required."]}
    if new_status != return_request.status and not return_request.can_transition_to(new_status):
        next_labels = ", ".join(
            _status_label(ReturnRequest.STATUS_CHOICES, value)
            for value in return_request.get_available_next_statuses()
        )
        return 400, {
            "status": (
                f"Invalid return status transition from "
                f"'{return_request.get_status_display()}'. "
                f"Next allowed statuses: {next_labels or 'none'}."
            )
        }

    has_changed = False
    if return_request.status != new_status:
        return_request.status = new_status
        has_changed = True
    if return_request.status_note != note:
        return_request.status_note = note
        has_changed = True

    if has_changed:
        return_request.save(update_fields=["status", "status_note", "updated"])
        ReturnStatusHistory.objects.create(
            return_request=return_request, status=return_request.status, note=note
        )

    refreshed = get_object_or_404(RETURN_DETAIL_QUERYSET, id=return_id)
    return _return_request_to_dict(refreshed)


@router.post("/{order_id}/wechat-pay/create/", response=API_RESPONSES)
def wechat_pay_create(request, order_id: int):
    payload = parse_json_body(request)
    if payload is None:
        payload = {}

    order = get_object_or_404(Order.objects.all(), id=order_id)
    access_error = _order_access_error(request, order, _email_proof(request, payload))
    if access_error:
        return access_error

    if order.paid:
        return 400, {"detail": "Order is already paid."}
    if order.status != Order.STATUS_PENDING:
        return 400, {"detail": "WeChat payment can only be created for pending orders."}

    cache_key = _wechat_pay_cache_key(order_id)
    existing_session = cache.get(cache_key)
    if existing_session and existing_session.get("status") == "pending":
        return _serialize_wechat_payment(order, existing_session)

    now = timezone.now()
    payment_session = {
        "status": "pending",
        "out_trade_no": f"TH{order.id}{uuid4().hex[:12].upper()}",
        "prepay_id": f"wx_prepay_{uuid4().hex}",
        "code_url": f"weixin://wxpay/bizpayurl?pr={uuid4().hex[:20]}",
        "amount": float(order.get_total_cost()),
        "currency": "CNY",
        "created_at": now,
        "expires_at": now + timedelta(seconds=WECHAT_PAY_TTL_SECONDS),
        "paid_at": None,
    }
    cache.set(cache_key, payment_session, WECHAT_PAY_TTL_SECONDS)
    return 201, _serialize_wechat_payment(order, payment_session)


@router.get("/{order_id}/wechat-pay/status/", response=API_RESPONSES)
def wechat_pay_status(request, order_id: int):
    order = get_object_or_404(Order.objects.all(), id=order_id)
    access_error = _order_access_error(request, order, _email_proof(request))
    if access_error:
        return access_error
    payment_session = cache.get(_wechat_pay_cache_key(order_id))
    if payment_session:
        return _serialize_wechat_payment(order, payment_session)

    if order.paid:
        return {
            "order_id": order.id,
            "payment_method": "wechat_pay",
            "status": "success",
            "order_status": order.status,
            "detail": "Order has been paid.",
        }
    if order.status_note.startswith("Refund completed"):
        return {
            "order_id": order.id,
            "payment_method": "wechat_pay",
            "status": "refunded",
            "order_status": order.status,
            "detail": order.status_note,
        }
    return {
        "order_id": order.id,
        "payment_method": "wechat_pay",
        "status": "not_initiated",
        "order_status": order.status,
        "detail": "Payment has not been initiated.",
    }


@router.post("/{order_id}/wechat-pay/confirm/", response=API_RESPONSES)
def wechat_pay_confirm(request, order_id: int):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    out_trade_no = str(payload.get("out_trade_no", "")).strip()
    if not out_trade_no:
        return 400, {"out_trade_no": ["This field is required."]}

    order = get_object_or_404(Order.objects.all(), id=order_id)
    access_error = _order_access_error(request, order, _email_proof(request, payload))
    if access_error:
        return access_error

    cache_key = _wechat_pay_cache_key(order_id)
    payment_session = cache.get(cache_key)
    if not payment_session:
        return 400, {"detail": "WeChat payment session not found or expired."}
    if payment_session.get("out_trade_no") != out_trade_no:
        return 400, {"detail": "Invalid WeChat payment transaction number."}

    if payment_session.get("status") != "success":
        payment_session["status"] = "success"
        payment_session["paid_at"] = timezone.now()
        cache.set(cache_key, payment_session, WECHAT_PAY_TTL_SECONDS)

    next_note = f"WeChat payment confirmed ({out_trade_no})"
    changed_fields = []
    if order.status == Order.STATUS_PENDING:
        order.status = Order.STATUS_PAID
        changed_fields.append("status")
    if not order.paid:
        order.paid = True
        changed_fields.append("paid")
    if order.status_note != next_note:
        order.status_note = next_note
        changed_fields.append("status_note")

    if changed_fields:
        changed_fields.append("updated")
        order.save(update_fields=changed_fields)
        OrderStatusHistory.objects.create(order=order, status=order.status, note=order.status_note)

    return _serialize_wechat_payment(order, payment_session)


@router.post("/{order_id}/refund/create/", response=API_RESPONSES)
def refund_create(request, order_id: int):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    reason = str(payload.get("reason", "")).strip()
    if not reason:
        return 400, {"reason": ["This field is required."]}

    order = get_object_or_404(Order.objects.all(), id=order_id)
    access_error = _order_access_error(request, order, _email_proof(request, payload))
    if access_error:
        return access_error

    if not order.paid:
        return 400, {"detail": "Only paid orders can request a refund."}

    order_total = float(order.get_total_cost())
    amount_value = payload.get("amount", order_total)
    amount_decimal = parse_decimal(amount_value)
    if amount_decimal is None or amount_decimal <= Decimal("0.00"):
        return 400, {"amount": ["Ensure this value is greater than 0."]}
    amount = float(amount_decimal)
    if amount > order_total:
        return 400, {"detail": "Refund amount cannot exceed order total amount."}

    cache_key = _refund_cache_key(order_id)
    existing_refund_session = cache.get(cache_key)
    if existing_refund_session and existing_refund_session.get("status") == "pending":
        return _serialize_refund(order, existing_refund_session)
    if existing_refund_session and existing_refund_session.get("status") == "success":
        return 400, {"detail": "Order has already been refunded."}

    payment_session = cache.get(_wechat_pay_cache_key(order_id)) or {}
    now = timezone.now()
    refund_session = {
        "status": "pending",
        "out_trade_no": payment_session.get("out_trade_no", f"TH{order.id}OFFLINE"),
        "out_refund_no": f"RF{order.id}{uuid4().hex[:12].upper()}",
        "amount": amount,
        "currency": "CNY",
        "reason": reason,
        "created_at": now,
        "expires_at": now + timedelta(seconds=REFUND_TTL_SECONDS),
        "refunded_at": None,
    }
    cache.set(cache_key, refund_session, REFUND_TTL_SECONDS)
    return 201, _serialize_refund(order, refund_session)


@router.get("/{order_id}/refund/status/", response=API_RESPONSES)
def refund_status(request, order_id: int):
    order = get_object_or_404(Order.objects.all(), id=order_id)
    access_error = _order_access_error(request, order, _email_proof(request))
    if access_error:
        return access_error
    refund_session = cache.get(_refund_cache_key(order_id))
    if refund_session:
        return _serialize_refund(order, refund_session)

    if not order.paid and order.status_note.startswith("Refund completed"):
        return {
            "order_id": order.id,
            "payment_method": "wechat_pay",
            "status": "success",
            "order_status": order.status,
            "detail": order.status_note,
        }

    return {
        "order_id": order.id,
        "payment_method": "wechat_pay",
        "status": "not_initiated",
        "order_status": order.status,
        "detail": "Refund has not been initiated.",
    }


@router.post("/{order_id}/refund/confirm/", response=API_RESPONSES)
def refund_confirm(request, order_id: int):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    out_refund_no = str(payload.get("out_refund_no", "")).strip()
    if not out_refund_no:
        return 400, {"out_refund_no": ["This field is required."]}

    order = get_object_or_404(Order.objects.all(), id=order_id)
    access_error = _order_access_error(request, order, _email_proof(request, payload))
    if access_error:
        return access_error

    cache_key = _refund_cache_key(order_id)
    refund_session = cache.get(cache_key)
    if not refund_session:
        return 400, {"detail": "Refund session not found or expired."}
    if refund_session.get("out_refund_no") != out_refund_no:
        return 400, {"detail": "Invalid refund transaction number."}

    if refund_session.get("status") != "success":
        refund_session["status"] = "success"
        refund_session["refunded_at"] = timezone.now()
        cache.set(cache_key, refund_session, REFUND_TTL_SECONDS)

    payment_cache_key = _wechat_pay_cache_key(order_id)
    payment_session = cache.get(payment_cache_key)
    if payment_session:
        payment_session["status"] = "refunded"
        payment_session["refunded_at"] = timezone.now()
        payment_session["out_refund_no"] = out_refund_no
        cache.set(payment_cache_key, payment_session, WECHAT_PAY_TTL_SECONDS)

    next_note = f"Refund completed ({out_refund_no})"
    changed_fields = []
    if order.paid:
        order.paid = False
        changed_fields.append("paid")
    if order.status_note != next_note:
        order.status_note = next_note
        changed_fields.append("status_note")
    if changed_fields:
        changed_fields.append("updated")
        order.save(update_fields=changed_fields)
        OrderStatusHistory.objects.create(order=order, status=order.status, note=order.status_note)

    return _serialize_refund(order, refund_session)
