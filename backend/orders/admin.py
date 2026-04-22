from django.contrib import admin

from .models import (
    Coupon,
    Order,
    OrderItem,
    OrderStatusHistory,
    ReturnRequest,
    ReturnStatusHistory,
)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    raw_id_fields = ("product",)


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    can_delete = False
    readonly_fields = ("status", "note", "created")
    fields = ("status", "note", "created")


class ReturnStatusHistoryInline(admin.TabularInline):
    model = ReturnStatusHistory
    extra = 0
    can_delete = False
    readonly_fields = ("status", "note", "created")
    fields = ("status", "note", "created")


class ReturnRequestInline(admin.TabularInline):
    model = ReturnRequest
    extra = 0
    can_delete = False
    readonly_fields = (
        "reason",
        "details",
        "status",
        "status_note",
        "requested_at",
        "updated",
    )
    fields = (
        "reason",
        "details",
        "status",
        "status_note",
        "requested_at",
        "updated",
    )


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "first_name",
        "last_name",
        "email",
        "address",
        "postal_code",
        "city",
        "coupon_code",
        "discount_amount",
        "status",
        "paid",
        "created",
        "updated",
    )
    list_filter = ("status", "paid", "created", "updated")
    inlines = (OrderItemInline, OrderStatusHistoryInline, ReturnRequestInline)


@admin.register(ReturnRequest)
class ReturnRequestAdmin(admin.ModelAdmin):
    list_display = ("id", "order", "status", "reason", "requested_at", "updated")
    list_filter = ("status", "requested_at", "updated")
    search_fields = ("order__email", "reason", "details")
    inlines = (ReturnStatusHistoryInline,)


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "discount_type",
        "discount_value",
        "min_order_amount",
        "active",
        "usage_limit",
        "used_count",
        "valid_from",
        "valid_to",
        "updated",
    )
    list_filter = ("active", "discount_type", "valid_from", "valid_to")
    search_fields = ("code",)
