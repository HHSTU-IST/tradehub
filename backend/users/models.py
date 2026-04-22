from django.conf import settings
from django.db import models


class ShippingAddress(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="shipping_addresses",
        on_delete=models.CASCADE,
    )
    recipient_name = models.CharField(max_length=50)
    phone = models.CharField(max_length=32)
    province = models.CharField(max_length=50)
    city = models.CharField(max_length=50)
    district = models.CharField(max_length=50, blank=True, default="")
    address_line = models.CharField(max_length=255)
    postal_code = models.CharField(max_length=20, blank=True, default="")
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-is_default", "-updated_at", "-id")
        indexes = (
            models.Index(fields=["user", "is_default"]),
            models.Index(fields=["-updated_at"]),
        )

    def __str__(self):
        return f"{self.recipient_name} ({self.user.username})"
