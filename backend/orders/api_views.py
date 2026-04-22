from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from cart.cart import Cart
from django.core.cache import cache
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import (
    Coupon,
    Order,
    OrderItem,
    OrderStatusHistory,
    ReturnRequest,
    ReturnStatusHistory,
)
from .serializers import (
    CouponManageSerializer,
    CouponSerializer,
    CouponValidateSerializer,
    OrderCreateSerializer,
    OrderDetailSerializer,
    OrderStatusUpdateSerializer,
    RefundConfirmSerializer,
    RefundCreateSerializer,
    ReturnRequestCreateSerializer,
    ReturnRequestSerializer,
    ReturnRequestStatusUpdateSerializer,
    WeChatPayConfirmSerializer,
)

ORDER_DETAIL_QUERYSET = Order.objects.prefetch_related(
    "items__product",
    "status_history",
    "return_requests__status_history",
)
RETURN_DETAIL_QUERYSET = ReturnRequest.objects.select_related("order").prefetch_related(
    "status_history"
)
WECHAT_PAY_CACHE_PREFIX = "orders:wechat-pay"
WECHAT_PAY_TTL_SECONDS = 15 * 60
REFUND_CACHE_PREFIX = "orders:refund"
REFUND_TTL_SECONDS = 60 * 60


def _require_admin(request):
    if not request.user.is_authenticated:
        return Response(
            {"detail": "Authentication required."},
            status=status.HTTP_401_UNAUTHORIZED,
        )
    if not request.user.is_staff:
        return Response(
            {"detail": "Admin access required."},
            status=status.HTTP_403_FORBIDDEN,
        )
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


@api_view(["GET"])
@permission_classes([AllowAny])
def coupon_list(request):
    queryset = Coupon.objects.all()
    if not (request.user.is_authenticated and request.user.is_staff):
        queryset = queryset.filter(active=True)

    serializer = CouponSerializer(queryset, many=True)
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([AllowAny])
def coupon_create(request):
    auth_error = _require_admin(request)
    if auth_error:
        return auth_error

    serializer = CouponManageSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    coupon = serializer.save()
    result = CouponSerializer(coupon)
    return Response(result.data, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([AllowAny])
def coupon_update(request, coupon_id):
    auth_error = _require_admin(request)
    if auth_error:
        return auth_error

    coupon = get_object_or_404(Coupon.objects.all(), id=coupon_id)
    serializer = CouponManageSerializer(coupon, data=request.data, partial=True)
    serializer.is_valid(raise_exception=True)
    updated_coupon = serializer.save()
    result = CouponSerializer(updated_coupon)
    return Response(result.data, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def coupon_validate(request):
    serializer = CouponValidateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    amount = serializer.validated_data["amount"]
    coupon, discount_amount, error_message = _evaluate_coupon(
        serializer.validated_data["code"],
        amount,
    )
    if coupon is None:
        return Response(
            {"valid": False, "detail": error_message},
            status=status.HTTP_400_BAD_REQUEST,
        )

    final_amount = amount - discount_amount
    if final_amount < Decimal("0.00"):
        final_amount = Decimal("0.00")

    return Response(
        {
            "valid": True,
            "coupon": CouponSerializer(coupon).data,
            "discount_amount": float(discount_amount),
            "final_amount": float(final_amount),
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def order_create(request):
    cart = Cart(request)
    if len(cart) == 0:
        return Response(
            {"detail": "Cart is empty."}, status=status.HTTP_400_BAD_REQUEST
        )

    serializer = OrderCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    coupon_code = serializer.validated_data.get("coupon_code", "")
    order_total = cart.get_total_price()
    coupon = None
    discount_amount = Decimal("0.00")

    if coupon_code.strip():
        coupon, discount_amount, error_message = _evaluate_coupon(coupon_code, order_total)
        if coupon is None:
            return Response(
                {"detail": error_message},
                status=status.HTTP_400_BAD_REQUEST,
            )

    order = serializer.save(
        coupon=coupon,
        coupon_code=coupon.code if coupon else "",
        discount_amount=discount_amount,
    )
    if coupon:
        coupon.used_count += 1
        coupon.save(update_fields=["used_count", "updated"])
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
        for item in cart
    ]
    OrderItem.objects.bulk_create(order_items)
    cart.clear()

    result = OrderDetailSerializer(order, context={"request": request})
    return Response(result.data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([AllowAny])
def order_list(request):
    queryset = ORDER_DETAIL_QUERYSET.all()
    email = request.query_params.get("email")
    if email:
        queryset = queryset.filter(email__iexact=email)

    serializer = OrderDetailSerializer(
        queryset, many=True, context={"request": request}
    )
    return Response(serializer.data)


@api_view(["GET"])
@permission_classes([AllowAny])
def order_detail(request, order_id):
    order = get_object_or_404(ORDER_DETAIL_QUERYSET, id=order_id)
    serializer = OrderDetailSerializer(order, context={"request": request})
    return Response(serializer.data)


@api_view(["GET"])
@permission_classes([AllowAny])
def order_tracking(request, order_id):
    order = get_object_or_404(ORDER_DETAIL_QUERYSET, id=order_id)
    serializer = OrderDetailSerializer(order, context={"request": request})
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([AllowAny])
def order_update_status(request, order_id):
    order = get_object_or_404(Order.objects.all(), id=order_id)
    serializer = OrderStatusUpdateSerializer(
        data=request.data, context={"order": order}
    )
    serializer.is_valid(raise_exception=True)

    new_status = serializer.validated_data["status"]
    note = serializer.validated_data["note"]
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

    refreshed_order = get_object_or_404(ORDER_DETAIL_QUERYSET, id=order_id)
    result = OrderDetailSerializer(refreshed_order, context={"request": request})
    return Response(result.data, status=status.HTTP_200_OK)


@api_view(["GET", "POST"])
@permission_classes([AllowAny])
def order_returns(request, order_id):
    order = get_object_or_404(ORDER_DETAIL_QUERYSET, id=order_id)

    if request.method == "GET":
        return_requests = order.return_requests.all()
        serializer = ReturnRequestSerializer(
            return_requests, many=True, context={"request": request}
        )
        return Response(serializer.data)

    if order.status != Order.STATUS_DELIVERED:
        return Response(
            {"detail": "Returns can only be requested for delivered orders."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    has_active_return = order.return_requests.filter(
        status__in=ReturnRequest.ACTIVE_STATUSES
    ).exists()
    if has_active_return:
        return Response(
            {"detail": "There is already an active return request for this order."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    serializer = ReturnRequestCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    return_request = ReturnRequest.objects.create(
        order=order,
        reason=serializer.validated_data["reason"],
        details=serializer.validated_data["details"],
        status=ReturnRequest.STATUS_REQUESTED,
        status_note="Return requested",
    )
    ReturnStatusHistory.objects.create(
        return_request=return_request,
        status=return_request.status,
        note=return_request.reason,
    )

    result = ReturnRequestSerializer(return_request, context={"request": request})
    return Response(result.data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([AllowAny])
def return_list(request):
    queryset = RETURN_DETAIL_QUERYSET.all()
    email = request.query_params.get("email")
    if email:
        queryset = queryset.filter(order__email__iexact=email)
    order_id = request.query_params.get("order_id")
    if order_id:
        queryset = queryset.filter(order_id=order_id)

    serializer = ReturnRequestSerializer(queryset, many=True, context={"request": request})
    return Response(serializer.data)


@api_view(["GET"])
@permission_classes([AllowAny])
def return_detail(request, return_id):
    return_request = get_object_or_404(RETURN_DETAIL_QUERYSET, id=return_id)
    serializer = ReturnRequestSerializer(return_request, context={"request": request})
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([AllowAny])
def return_update_status(request, return_id):
    return_request = get_object_or_404(ReturnRequest.objects.select_related("order"), id=return_id)
    serializer = ReturnRequestStatusUpdateSerializer(
        data=request.data, context={"return_request": return_request}
    )
    serializer.is_valid(raise_exception=True)

    new_status = serializer.validated_data["status"]
    note = serializer.validated_data["note"]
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
            return_request=return_request,
            status=return_request.status,
            note=note,
        )

    refreshed = get_object_or_404(RETURN_DETAIL_QUERYSET, id=return_id)
    result = ReturnRequestSerializer(refreshed, context={"request": request})
    return Response(result.data, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def wechat_pay_create(request, order_id):
    order = get_object_or_404(Order.objects.all(), id=order_id)

    if order.paid:
        return Response(
            {"detail": "Order is already paid."},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if order.status != Order.STATUS_PENDING:
        return Response(
            {
                "detail": (
                    "WeChat payment can only be created for pending orders."
                )
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    cache_key = _wechat_pay_cache_key(order_id)
    existing_session = cache.get(cache_key)
    if existing_session and existing_session.get("status") == "pending":
        return Response(
            _serialize_wechat_payment(order, existing_session),
            status=status.HTTP_200_OK,
        )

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

    return Response(
        _serialize_wechat_payment(order, payment_session),
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def wechat_pay_status(request, order_id):
    order = get_object_or_404(Order.objects.all(), id=order_id)
    payment_session = cache.get(_wechat_pay_cache_key(order_id))

    if payment_session:
        return Response(_serialize_wechat_payment(order, payment_session))

    if order.paid:
        return Response(
            {
                "order_id": order.id,
                "payment_method": "wechat_pay",
                "status": "success",
                "order_status": order.status,
                "detail": "Order has been paid.",
            }
        )

    if order.status_note.startswith("Refund completed"):
        return Response(
            {
                "order_id": order.id,
                "payment_method": "wechat_pay",
                "status": "refunded",
                "order_status": order.status,
                "detail": order.status_note,
            }
        )

    return Response(
        {
            "order_id": order.id,
            "payment_method": "wechat_pay",
            "status": "not_initiated",
            "order_status": order.status,
            "detail": "Payment has not been initiated.",
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def wechat_pay_confirm(request, order_id):
    order = get_object_or_404(Order.objects.all(), id=order_id)
    serializer = WeChatPayConfirmSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    cache_key = _wechat_pay_cache_key(order_id)
    payment_session = cache.get(cache_key)
    if not payment_session:
        return Response(
            {"detail": "WeChat payment session not found or expired."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    out_trade_no = serializer.validated_data["out_trade_no"]
    if payment_session.get("out_trade_no") != out_trade_no:
        return Response(
            {"detail": "Invalid WeChat payment transaction number."},
            status=status.HTTP_400_BAD_REQUEST,
        )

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
        changed_fields.extend(["updated"])
        order.save(update_fields=changed_fields)
        OrderStatusHistory.objects.create(
            order=order,
            status=order.status,
            note=order.status_note,
        )

    return Response(_serialize_wechat_payment(order, payment_session))


@api_view(["POST"])
@permission_classes([AllowAny])
def refund_create(request, order_id):
    order = get_object_or_404(Order.objects.all(), id=order_id)
    if not order.paid:
        return Response(
            {"detail": "Only paid orders can request a refund."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    serializer = RefundCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    reason = serializer.validated_data["reason"]

    order_total = float(order.get_total_cost())
    amount = float(serializer.validated_data.get("amount", order_total))
    if amount > order_total:
        return Response(
            {"detail": "Refund amount cannot exceed order total amount."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    cache_key = _refund_cache_key(order_id)
    existing_refund_session = cache.get(cache_key)
    if existing_refund_session and existing_refund_session.get("status") == "pending":
        return Response(
            _serialize_refund(order, existing_refund_session),
            status=status.HTTP_200_OK,
        )
    if existing_refund_session and existing_refund_session.get("status") == "success":
        return Response(
            {"detail": "Order has already been refunded."},
            status=status.HTTP_400_BAD_REQUEST,
        )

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
    return Response(_serialize_refund(order, refund_session), status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([AllowAny])
def refund_status(request, order_id):
    order = get_object_or_404(Order.objects.all(), id=order_id)
    refund_session = cache.get(_refund_cache_key(order_id))

    if refund_session:
        return Response(_serialize_refund(order, refund_session))

    if not order.paid and order.status_note.startswith("Refund completed"):
        return Response(
            {
                "order_id": order.id,
                "payment_method": "wechat_pay",
                "status": "success",
                "order_status": order.status,
                "detail": order.status_note,
            }
        )

    return Response(
        {
            "order_id": order.id,
            "payment_method": "wechat_pay",
            "status": "not_initiated",
            "order_status": order.status,
            "detail": "Refund has not been initiated.",
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def refund_confirm(request, order_id):
    order = get_object_or_404(Order.objects.all(), id=order_id)
    serializer = RefundConfirmSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    cache_key = _refund_cache_key(order_id)
    refund_session = cache.get(cache_key)
    if not refund_session:
        return Response(
            {"detail": "Refund session not found or expired."},
            status=status.HTTP_400_BAD_REQUEST,
        )

    out_refund_no = serializer.validated_data["out_refund_no"]
    if refund_session.get("out_refund_no") != out_refund_no:
        return Response(
            {"detail": "Invalid refund transaction number."},
            status=status.HTTP_400_BAD_REQUEST,
        )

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
        OrderStatusHistory.objects.create(
            order=order,
            status=order.status,
            note=order.status_note,
        )

    return Response(_serialize_refund(order, refund_session), status=status.HTTP_200_OK)
