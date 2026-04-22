from decimal import Decimal

from rest_framework import serializers

from .models import (
    Coupon,
    Order,
    OrderItem,
    OrderStatusHistory,
    ReturnRequest,
    ReturnStatusHistory,
)


class OrderItemSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source="product.id", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = (
            "id",
            "product_id",
            "product_name",
            "price",
            "quantity",
            "total_price",
        )

    def get_total_price(self, obj):
        return float(obj.get_cost())


class OrderCreateSerializer(serializers.ModelSerializer):
    coupon_code = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=32,
        write_only=True,
    )

    class Meta:
        model = Order
        fields = (
            "first_name",
            "last_name",
            "email",
            "address",
            "postal_code",
            "city",
            "coupon_code",
        )


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = OrderStatusHistory
        fields = ("id", "status", "status_display", "note", "created")


class ReturnStatusHistorySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = ReturnStatusHistory
        fields = ("id", "status", "status_display", "note", "created")


class ReturnRequestSerializer(serializers.ModelSerializer):
    order_id = serializers.IntegerField(source="order.id", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    status_history = ReturnStatusHistorySerializer(many=True, read_only=True)
    available_next_statuses = serializers.SerializerMethodField()

    class Meta:
        model = ReturnRequest
        fields = (
            "id",
            "order_id",
            "reason",
            "details",
            "status",
            "status_display",
            "status_note",
            "requested_at",
            "updated",
            "available_next_statuses",
            "status_history",
        )

    def get_available_next_statuses(self, obj):
        labels = dict(ReturnRequest.STATUS_CHOICES)
        return [
            {"value": value, "label": labels[value]}
            for value in obj.get_available_next_statuses()
        ]


class OrderDetailSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    subtotal_cost = serializers.SerializerMethodField()
    discount_amount = serializers.SerializerMethodField()
    coupon_code = serializers.CharField(read_only=True)
    total_cost = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    status_history = OrderStatusHistorySerializer(many=True, read_only=True)
    return_requests = ReturnRequestSerializer(many=True, read_only=True)
    available_next_statuses = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = (
            "id",
            "first_name",
            "last_name",
            "email",
            "address",
            "postal_code",
            "city",
            "status",
            "status_display",
            "status_note",
            "available_next_statuses",
            "paid",
            "created",
            "updated",
            "items",
            "status_history",
            "return_requests",
            "subtotal_cost",
            "discount_amount",
            "coupon_code",
            "total_cost",
        )

    def get_subtotal_cost(self, obj):
        return float(obj.get_subtotal_cost())

    def get_discount_amount(self, obj):
        return float(obj.discount_amount)

    def get_total_cost(self, obj):
        return float(obj.get_total_cost())

    def get_available_next_statuses(self, obj):
        labels = dict(Order.STATUS_CHOICES)
        return [
            {"value": value, "label": labels[value]}
            for value in obj.get_available_next_statuses()
        ]


class OrderStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.STATUS_CHOICES)
    note = serializers.CharField(
        required=False, allow_blank=True, max_length=255, default=""
    )

    def validate(self, attrs):
        order = self.context["order"]
        new_status = attrs["status"]

        if new_status == order.status:
            return attrs

        if not order.can_transition_to(new_status):
            labels = dict(Order.STATUS_CHOICES)
            next_labels = ", ".join(
                labels[value] for value in order.get_available_next_statuses()
            )
            raise serializers.ValidationError(
                {
                    "status": (
                        f"Invalid status transition from '{order.get_status_display()}'. "
                        f"Next allowed statuses: {next_labels or 'none'}."
                    )
                }
            )
        return attrs


class ReturnRequestCreateSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)
    details = serializers.CharField(required=False, allow_blank=True, default="")


class ReturnRequestStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=ReturnRequest.STATUS_CHOICES)
    note = serializers.CharField(
        required=False, allow_blank=True, max_length=255, default=""
    )

    def validate(self, attrs):
        return_request = self.context["return_request"]
        new_status = attrs["status"]

        if new_status == return_request.status:
            return attrs

        if not return_request.can_transition_to(new_status):
            labels = dict(ReturnRequest.STATUS_CHOICES)
            next_labels = ", ".join(
                labels[value] for value in return_request.get_available_next_statuses()
            )
            raise serializers.ValidationError(
                {
                    "status": (
                        f"Invalid return status transition from "
                        f"'{return_request.get_status_display()}'. "
                        f"Next allowed statuses: {next_labels or 'none'}."
                    )
                }
            )
        return attrs


class WeChatPayConfirmSerializer(serializers.Serializer):
    out_trade_no = serializers.CharField(max_length=64)


class RefundCreateSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)
    amount = serializers.DecimalField(
        max_digits=10, decimal_places=2, required=False, min_value=Decimal("0.01")
    )


class RefundConfirmSerializer(serializers.Serializer):
    out_refund_no = serializers.CharField(max_length=64)


class CouponSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = (
            "id",
            "code",
            "discount_type",
            "discount_value",
            "min_order_amount",
            "active",
            "valid_from",
            "valid_to",
            "usage_limit",
            "used_count",
            "created",
            "updated",
        )
        read_only_fields = ("id", "used_count", "created", "updated")


class CouponValidateSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=32)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))


class CouponManageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Coupon
        fields = (
            "code",
            "discount_type",
            "discount_value",
            "min_order_amount",
            "active",
            "valid_from",
            "valid_to",
            "usage_limit",
        )

    def validate_code(self, value):
        normalized = value.strip().upper()
        queryset = Coupon.objects.filter(code__iexact=normalized)
        if self.instance is not None:
            queryset = queryset.exclude(id=self.instance.id)
        if queryset.exists():
            raise serializers.ValidationError("Coupon code already exists.")
        return normalized

    def validate(self, attrs):
        discount_type = attrs.get("discount_type")
        discount_value = attrs.get("discount_value")
        if discount_type is None and self.instance is not None:
            discount_type = self.instance.discount_type
        if discount_value is None and self.instance is not None:
            discount_value = self.instance.discount_value

        if (
            discount_type == Coupon.DISCOUNT_TYPE_PERCENT
            and discount_value is not None
            and discount_value > Decimal("100.00")
        ):
            raise serializers.ValidationError(
                {"discount_value": "Percent discount cannot exceed 100."}
            )

        valid_from = attrs.get("valid_from")
        valid_to = attrs.get("valid_to")
        if valid_from is None and self.instance is not None:
            valid_from = self.instance.valid_from
        if valid_to is None and self.instance is not None:
            valid_to = self.instance.valid_to

        if valid_from and valid_to and valid_from >= valid_to:
            raise serializers.ValidationError(
                {"valid_to": "valid_to must be later than valid_from."}
            )
        return attrs
