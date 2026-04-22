from decimal import ROUND_HALF_UP, Decimal

from django.db import models


class Coupon(models.Model):
    DISCOUNT_TYPE_PERCENT = "percent"
    DISCOUNT_TYPE_FIXED = "fixed"
    DISCOUNT_TYPE_CHOICES = (
        (DISCOUNT_TYPE_PERCENT, "Percent"),
        (DISCOUNT_TYPE_FIXED, "Fixed Amount"),
    )

    code = models.CharField(max_length=32, unique=True)
    discount_type = models.CharField(
        max_length=10, choices=DISCOUNT_TYPE_CHOICES, default=DISCOUNT_TYPE_PERCENT
    )
    discount_value = models.DecimalField(max_digits=10, decimal_places=2)
    min_order_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    active = models.BooleanField(default=True)
    valid_from = models.DateTimeField(blank=True, null=True)
    valid_to = models.DateTimeField(blank=True, null=True)
    usage_limit = models.PositiveIntegerField(blank=True, null=True)
    used_count = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created",)
        indexes = (models.Index(fields=["code"]), models.Index(fields=["active"]))

    def __str__(self):
        return self.code

    def get_discount_amount(self, amount):
        amount_value = Decimal(amount)
        if amount_value <= Decimal("0.00"):
            return Decimal("0.00")

        if self.discount_type == self.DISCOUNT_TYPE_PERCENT:
            discount = (amount_value * self.discount_value) / Decimal("100")
        else:
            discount = self.discount_value

        if discount > amount_value:
            discount = amount_value

        return discount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class Order(models.Model):
    STATUS_PENDING = "pending"
    STATUS_PAID = "paid"
    STATUS_PROCESSING = "processing"
    STATUS_SHIPPED = "shipped"
    STATUS_DELIVERED = "delivered"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = (
        (STATUS_PENDING, "Pending"),
        (STATUS_PAID, "Paid"),
        (STATUS_PROCESSING, "Processing"),
        (STATUS_SHIPPED, "Shipped"),
        (STATUS_DELIVERED, "Delivered"),
        (STATUS_CANCELLED, "Cancelled"),
    )

    STATUS_TRANSITIONS = (
        (STATUS_PENDING, (STATUS_PAID, STATUS_CANCELLED)),
        (STATUS_PAID, (STATUS_PROCESSING, STATUS_CANCELLED)),
        (STATUS_PROCESSING, (STATUS_SHIPPED, STATUS_CANCELLED)),
        (STATUS_SHIPPED, (STATUS_DELIVERED,)),
        (STATUS_DELIVERED, ()),
        (STATUS_CANCELLED, ()),
    )

    PAID_STATUSES = frozenset(
        (STATUS_PAID, STATUS_PROCESSING, STATUS_SHIPPED, STATUS_DELIVERED)
    )

    first_name = models.CharField(max_length=50)
    last_name = models.CharField(max_length=50)
    email = models.EmailField()
    address = models.CharField(max_length=250)
    postal_code = models.CharField(max_length=20)
    city = models.CharField(max_length=100)
    coupon = models.ForeignKey(
        Coupon, related_name="orders", on_delete=models.SET_NULL, blank=True, null=True
    )
    coupon_code = models.CharField(max_length=32, blank=True, default="")
    discount_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    status_note = models.CharField(max_length=255, blank=True, default="")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)
    paid = models.BooleanField(default=False)

    class Meta:
        ordering = ("-created",)
        indexes = (models.Index(fields=["-created"]), models.Index(fields=["status"]))

    def __str__(self):
        return f"Order {self.id}"

    def get_subtotal_cost(self):
        return sum(item.get_cost() for item in self.items.all())

    def get_total_cost(self):
        subtotal = self.get_subtotal_cost()
        total = subtotal - self.discount_amount
        if total < Decimal("0.00"):
            return Decimal("0.00")
        return total

    def get_available_next_statuses(self):
        for current_status, next_statuses in self.STATUS_TRANSITIONS:
            if current_status == self.status:
                return next_statuses
        return ()

    def can_transition_to(self, new_status):
        return new_status in self.get_available_next_statuses()


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(
        "shop.Product", related_name="order_items", on_delete=models.CASCADE
    )
    price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    def __str__(self):
        return str(self.id)

    def get_cost(self):
        return self.price * self.quantity


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(
        Order, related_name="status_history", on_delete=models.CASCADE
    )
    status = models.CharField(max_length=20, choices=Order.STATUS_CHOICES)
    note = models.CharField(max_length=255, blank=True, default="")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created",)

    def __str__(self):
        return f"Order {self.order_id} - {self.status}"


class ReturnRequest(models.Model):
    STATUS_REQUESTED = "requested"
    STATUS_REVIEWING = "reviewing"
    STATUS_APPROVED = "approved"
    STATUS_REJECTED = "rejected"
    STATUS_RECEIVED = "received"
    STATUS_COMPLETED = "completed"
    STATUS_CANCELLED = "cancelled"

    STATUS_CHOICES = (
        (STATUS_REQUESTED, "Return Requested"),
        (STATUS_REVIEWING, "Reviewing"),
        (STATUS_APPROVED, "Approved"),
        (STATUS_REJECTED, "Rejected"),
        (STATUS_RECEIVED, "Received"),
        (STATUS_COMPLETED, "Return Completed"),
        (STATUS_CANCELLED, "Cancelled"),
    )

    STATUS_TRANSITIONS = (
        (STATUS_REQUESTED, (STATUS_REVIEWING, STATUS_CANCELLED)),
        (STATUS_REVIEWING, (STATUS_APPROVED, STATUS_REJECTED, STATUS_CANCELLED)),
        (STATUS_APPROVED, (STATUS_RECEIVED, STATUS_CANCELLED)),
        (STATUS_RECEIVED, (STATUS_COMPLETED,)),
        (STATUS_REJECTED, ()),
        (STATUS_COMPLETED, ()),
        (STATUS_CANCELLED, ()),
    )

    ACTIVE_STATUSES = frozenset(
        (STATUS_REQUESTED, STATUS_REVIEWING, STATUS_APPROVED, STATUS_RECEIVED)
    )

    order = models.ForeignKey(
        Order, related_name="return_requests", on_delete=models.CASCADE
    )
    reason = models.CharField(max_length=255)
    details = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_REQUESTED
    )
    status_note = models.CharField(max_length=255, blank=True, default="")
    requested_at = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-requested_at",)
        indexes = (
            models.Index(fields=["status"]),
            models.Index(fields=["-requested_at"]),
        )

    def __str__(self):
        return f"ReturnRequest {self.id} for Order {self.order_id}"

    def get_available_next_statuses(self):
        for current_status, next_statuses in self.STATUS_TRANSITIONS:
            if current_status == self.status:
                return next_statuses
        return ()

    def can_transition_to(self, new_status):
        return new_status in self.get_available_next_statuses()


class ReturnStatusHistory(models.Model):
    return_request = models.ForeignKey(
        ReturnRequest, related_name="status_history", on_delete=models.CASCADE
    )
    status = models.CharField(max_length=20, choices=ReturnRequest.STATUS_CHOICES)
    note = models.CharField(max_length=255, blank=True, default="")
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created",)

    def __str__(self):
        return f"Return {self.return_request_id} - {self.status}"
