from django.contrib import admin

from .models import ShippingAddress


@admin.register(ShippingAddress)
class ShippingAddressAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "recipient_name",
        "phone",
        "city",
        "is_default",
        "updated_at",
    )
    list_filter = ("is_default", "province", "city")
    search_fields = ("user__username", "recipient_name", "phone", "address_line")
    ordering = ("-updated_at",)
