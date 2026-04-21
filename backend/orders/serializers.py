from rest_framework import serializers

from .models import Order, OrderItem, OrderStatusHistory


class OrderItemSerializer(serializers.ModelSerializer):
    product_id = serializers.IntegerField(source="product.id", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product_id",
            "product_name",
            "price",
            "quantity",
            "total_price",
        ]

    def get_total_price(self, obj):
        return float(obj.get_cost())


class OrderCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Order
        fields = ["first_name", "last_name", "email", "address", "postal_code", "city"]


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = OrderStatusHistory
        fields = ["id", "status", "status_display", "note", "created"]


class OrderDetailSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    total_cost = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    status_history = OrderStatusHistorySerializer(many=True, read_only=True)
    available_next_statuses = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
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
            "total_cost",
        ]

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
