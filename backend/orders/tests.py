from common.http_status import status
from common.testing import APIClient
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db.models import F
from django.test import TestCase
from shop.models import Category, Product

from orders.models import (
    Coupon,
    Order,
    OrderItem,
    OrderStatusHistory,
    ReturnRequest,
    ReturnStatusHistory,
)

User = get_user_model()


class OrderApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.category = Category.objects.create(name="Electronics", slug="electronics")
        self.product = Product.objects.create(
            category=self.category,
            name="Keyboard",
            slug="keyboard",
            price="99.00",
            available=True,
        )
        self.other_product = Product.objects.create(
            category=self.category,
            name="Mouse",
            slug="mouse",
            price="49.00",
            available=True,
        )
        self.order_payload = {
            "first_name": "John",
            "last_name": "Doe",
            "email": "john@example.com",
            "address": "123 Main St",
            "postal_code": "12345",
            "city": "New York",
        }
        self.admin_user = User.objects.create_user(
            username="orders_admin",
            email="orders-admin@example.com",
            password="Orders" + "Admin123!",
            is_staff=True,
        )

    def _set_cart(self, items):
        session = self.client.session
        session[settings.CART_SESSION_ID] = items
        session.save()

    def _create_delivered_order(self):
        order = Order.objects.create(
            **self.order_payload, status=Order.STATUS_DELIVERED, paid=True
        )
        OrderItem.objects.create(
            order=order, product=self.product, price="99.00", quantity=1
        )
        OrderStatusHistory.objects.create(
            order=order, status=Order.STATUS_DELIVERED, note="Delivered"
        )
        return order

    def _create_pending_order(self):
        order = Order.objects.create(**self.order_payload)
        OrderItem.objects.create(
            order=order, product=self.product, price="99.00", quantity=1
        )
        OrderStatusHistory.objects.create(
            order=order, status=Order.STATUS_PENDING, note="Order created"
        )
        return order

    def _create_paid_order(self):
        order = self._create_pending_order()
        create_response = self.client.post(
            f"/api/orders/{order.id}/wechat-pay/create/",
            {"email": order.email},
            format="json",
        )
        out_trade_no = create_response.data["out_trade_no"]
        confirm_response = self.client.post(
            f"/api/orders/{order.id}/wechat-pay/confirm/",
            {"out_trade_no": out_trade_no, "email": order.email},
            format="json",
        )
        assert confirm_response.status_code == status.HTTP_200_OK
        order.refresh_from_db()
        return order

    def test_create_order_successfully(self):
        self._set_cart({str(self.product.id): {"quantity": 2, "price": "99.00"}})

        response = self.client.post(
            "/api/orders/create/", self.order_payload, format="json"
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert Order.objects.count() == 1
        order = Order.objects.first()
        assert order is not None
        assert order.email == "john@example.com"
        assert order.status == Order.STATUS_PENDING
        assert order.status_note == ""
        assert float(order.discount_amount) == 0.0
        assert order.coupon_code == ""
        assert order.items.count() == 1
        assert order.status_history.count() == 1
        assert order.status_history.first().status == Order.STATUS_PENDING
        assert order.status_history.first().note == "Order created"
        item = order.items.first()
        assert item is not None
        assert item.product_id == self.product.id
        assert item.quantity == 2
        assert float(order.get_total_cost()) == 198.0
        assert response.data["status"] == Order.STATUS_PENDING
        assert float(response.data["discount_amount"]) == 0.0

        session = self.client.session
        assert settings.CART_SESSION_ID not in session

    def test_create_order_with_empty_cart_returns_400(self):
        response = self.client.post(
            "/api/orders/create/", self.order_payload, format="json"
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Cart is empty."
        assert Order.objects.count() == 0

    def test_create_order_with_coupon_successfully(self):
        self._set_cart({str(self.product.id): {"quantity": 2, "price": "99.00"}})
        coupon = Coupon.objects.create(
            code="WELCOME10",
            discount_type=Coupon.DISCOUNT_TYPE_PERCENT,
            discount_value="10.00",
            min_order_amount="100.00",
            active=True,
        )

        response = self.client.post(
            "/api/orders/create/",
            {**self.order_payload, "coupon_code": "welcome10"},
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED
        order = Order.objects.get(id=response.data["id"])
        assert order.coupon_id == coupon.id
        assert order.coupon_code == "WELCOME10"
        assert float(order.discount_amount) == 19.8
        assert float(order.get_subtotal_cost()) == 198.0
        assert float(order.get_total_cost()) == 178.2
        assert float(response.data["discount_amount"]) == 19.8
        assert float(response.data["subtotal_cost"]) == 198.0
        assert float(response.data["total_cost"]) == 178.2

        coupon.refresh_from_db()
        assert coupon.used_count == 1

    def test_create_order_reject_invalid_coupon(self):
        self._set_cart({str(self.product.id): {"quantity": 1, "price": "99.00"}})
        response = self.client.post(
            "/api/orders/create/",
            {**self.order_payload, "coupon_code": "NOT-EXIST"},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Coupon not found."

    def test_list_and_detail_orders(self):
        order = Order.objects.create(**self.order_payload)
        OrderItem.objects.create(
            order=order, product=self.product, price="99.00", quantity=1
        )
        OrderItem.objects.create(
            order=order, product=self.other_product, price="49.00", quantity=2
        )

        list_response = self.client.get(
            "/api/orders/", {"email": "john@example.com"}
        )
        assert list_response.status_code == status.HTTP_200_OK
        assert len(list_response.data) == 1
        assert list_response.data[0]["id"] == order.id
        assert float(list_response.data[0]["total_cost"]) == 197.0
        assert len(list_response.data[0]["items"]) == 2

        detail_response = self.client.get(
            f"/api/orders/{order.id}/", {"email": "john@example.com"}
        )
        assert detail_response.status_code == status.HTTP_200_OK
        assert detail_response.data["id"] == order.id
        assert len(detail_response.data["items"]) == 2
        assert detail_response.data["items"][0]["product_name"] in {"Keyboard", "Mouse"}

    def test_filter_orders_by_email(self):
        first_order = Order.objects.create(**self.order_payload)
        second_order = Order.objects.create(
            first_name="Alice",
            last_name="Lee",
            email="alice@example.com",
            address="Road 1",
            postal_code="20000",
            city="Shanghai",
        )
        assert first_order.id != second_order.id

        response = self.client.get("/api/orders/?email=alice@example.com")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]["email"] == "alice@example.com"

    def test_validate_coupon_success(self):
        Coupon.objects.create(
            code="SAVE20",
            discount_type=Coupon.DISCOUNT_TYPE_PERCENT,
            discount_value="20.00",
            min_order_amount="50.00",
            active=True,
        )
        response = self.client.post(
            "/api/orders/coupons/validate/",
            {"code": "save20", "amount": "100.00"},
            format="json",
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["valid"] is True
        assert response.data["coupon"]["code"] == "SAVE20"
        assert response.data["discount_amount"] == 20.0
        assert response.data["final_amount"] == 80.0

    def test_validate_coupon_reject_min_amount(self):
        Coupon.objects.create(
            code="FULL30",
            discount_type=Coupon.DISCOUNT_TYPE_FIXED,
            discount_value="30.00",
            min_order_amount="120.00",
            active=True,
        )
        response = self.client.post(
            "/api/orders/coupons/validate/",
            {"code": "FULL30", "amount": "99.00"},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["valid"] is False
        assert "Order amount must be at least 120.00" in response.data["detail"]

    def test_coupon_admin_create_and_update(self):
        self.client.force_login(self.admin_user)

        create_response = self.client.post(
            "/api/orders/coupons/create/",
            {
                "code": "flash50",
                "discount_type": Coupon.DISCOUNT_TYPE_PERCENT,
                "discount_value": "50.00",
                "min_order_amount": "200.00",
                "active": True,
            },
            format="json",
        )
        assert create_response.status_code == status.HTTP_201_CREATED
        coupon_id = create_response.data["id"]
        assert create_response.data["code"] == "FLASH50"

        update_response = self.client.post(
            f"/api/orders/coupons/{coupon_id}/update/", {"active": False}, format="json"
        )
        assert update_response.status_code == status.HTTP_200_OK
        assert update_response.data["active"] is False

    def test_coupon_admin_create_requires_staff(self):
        response = self.client.post(
            "/api/orders/coupons/create/",
            {
                "code": "NOADMIN",
                "discount_type": Coupon.DISCOUNT_TYPE_PERCENT,
                "discount_value": "10.00",
                "min_order_amount": "0.00",
                "active": True,
            },
            format="json",
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data["detail"] == "Authentication required."

    def test_coupon_list_for_public_only_returns_active(self):
        Coupon.objects.create(
            code="ACTIVE10",
            discount_type=Coupon.DISCOUNT_TYPE_PERCENT,
            discount_value="10.00",
            active=True,
        )
        Coupon.objects.create(
            code="INACTIVE10",
            discount_type=Coupon.DISCOUNT_TYPE_PERCENT,
            discount_value="10.00",
            active=False,
        )

        response = self.client.get("/api/orders/coupons/")

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1
        assert response.data[0]["code"] == "ACTIVE10"

    def test_coupon_list_for_admin_returns_all(self):
        Coupon.objects.create(
            code="ACTIVE20",
            discount_type=Coupon.DISCOUNT_TYPE_PERCENT,
            discount_value="20.00",
            active=True,
        )
        Coupon.objects.create(
            code="INACTIVE20",
            discount_type=Coupon.DISCOUNT_TYPE_PERCENT,
            discount_value="20.00",
            active=False,
        )
        self.client.force_login(self.admin_user)

        response = self.client.get("/api/orders/coupons/")

        assert response.status_code == status.HTTP_200_OK
        codes = {item["code"] for item in response.data}
        assert codes == {"ACTIVE20", "INACTIVE20"}

    def test_order_tracking_endpoint(self):
        order = Order.objects.create(**self.order_payload)
        OrderItem.objects.create(
            order=order, product=self.product, price="99.00", quantity=1
        )
        OrderStatusHistory.objects.create(
            order=order, status=Order.STATUS_PENDING, note="Order created"
        )
        OrderStatusHistory.objects.create(
            order=order, status=Order.STATUS_PAID, note="Payment confirmed"
        )

        response = self.client.get(
            f"/api/orders/{order.id}/tracking/", {"email": "john@example.com"}
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["status_history"][0]["status"] == Order.STATUS_PENDING
        assert response.data["status_history"][1]["status"] == Order.STATUS_PAID

    def test_update_order_status(self):
        self._set_cart({str(self.product.id): {"quantity": 1, "price": "99.00"}})
        create_response = self.client.post(
            "/api/orders/create/", self.order_payload, format="json"
        )
        order_id = create_response.data["id"]
        self.client.force_login(self.admin_user)

        update_response = self.client.post(
            f"/api/orders/{order_id}/status/",
            {"status": Order.STATUS_PAID, "note": "Payment received"},
            format="json",
        )

        assert update_response.status_code == status.HTTP_200_OK
        assert update_response.data["status"] == Order.STATUS_PAID
        assert update_response.data["paid"] is True

        order = Order.objects.get(id=order_id)
        assert order.status == Order.STATUS_PAID
        assert order.paid is True
        assert order.status_note == "Payment received"
        assert order.status_history.count() == 2
        assert order.status_history.last().status == Order.STATUS_PAID

    def test_update_order_status_reject_invalid_transition(self):
        self._set_cart({str(self.product.id): {"quantity": 1, "price": "99.00"}})
        create_response = self.client.post(
            "/api/orders/create/", self.order_payload, format="json"
        )
        order_id = create_response.data["id"]
        self.client.force_login(self.admin_user)

        invalid_response = self.client.post(
            f"/api/orders/{order_id}/status/",
            {"status": Order.STATUS_SHIPPED, "note": "Skip steps"},
            format="json",
        )

        assert invalid_response.status_code == status.HTTP_400_BAD_REQUEST
        assert "status" in invalid_response.data

    def test_create_wechat_payment_session_success(self):
        order = self._create_pending_order()
        response = self.client.post(
            f"/api/orders/{order.id}/wechat-pay/create/",
            {"email": order.email},
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["payment_method"] == "wechat_pay"
        assert response.data["status"] == "pending"
        assert response.data["order_id"] == order.id
        assert response.data["amount"] == 99.0
        assert response.data["out_trade_no"]
        assert response.data["prepay_id"]
        assert response.data["code_url"].startswith("weixin://")

        status_response = self.client.get(
            f"/api/orders/{order.id}/wechat-pay/status/",
            {"email": order.email},
        )
        assert status_response.status_code == status.HTTP_200_OK
        assert status_response.data["status"] == "pending"

    def test_wechat_payment_status_not_initiated(self):
        order = self._create_pending_order()
        response = self.client.get(
            f"/api/orders/{order.id}/wechat-pay/status/",
            {"email": order.email},
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["status"] == "not_initiated"
        assert response.data["order_status"] == Order.STATUS_PENDING

    def test_confirm_wechat_payment_updates_order_status(self):
        order = self._create_pending_order()
        create_response = self.client.post(
            f"/api/orders/{order.id}/wechat-pay/create/",
            {"email": order.email},
            format="json",
        )
        out_trade_no = create_response.data["out_trade_no"]

        confirm_response = self.client.post(
            f"/api/orders/{order.id}/wechat-pay/confirm/",
            {"out_trade_no": out_trade_no, "email": order.email},
            format="json",
        )
        assert confirm_response.status_code == status.HTTP_200_OK
        assert confirm_response.data["status"] == "success"

        order.refresh_from_db()
        assert order.paid is True
        assert order.status == Order.STATUS_PAID
        assert "WeChat payment confirmed" in order.status_note
        assert order.status_history.last().status == Order.STATUS_PAID

        status_response = self.client.get(
            f"/api/orders/{order.id}/wechat-pay/status/",
            {"email": order.email},
        )
        assert status_response.status_code == status.HTTP_200_OK
        assert status_response.data["status"] == "success"

    def test_create_wechat_payment_reject_paid_order(self):
        order = self._create_delivered_order()
        response = self.client.post(
            f"/api/orders/{order.id}/wechat-pay/create/",
            {"email": order.email},
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Order is already paid."

    def test_create_refund_session_success(self):
        order = self._create_paid_order()
        response = self.client.post(
            f"/api/orders/{order.id}/refund/create/",
            {"reason": "Customer requested refund", "amount": "50.00", "email": order.email},
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == "pending"
        assert response.data["order_id"] == order.id
        assert response.data["out_refund_no"]
        assert response.data["out_trade_no"]
        assert response.data["amount"] == 50.0
        assert response.data["reason"] == "Customer requested refund"

        status_response = self.client.get(
            f"/api/orders/{order.id}/refund/status/",
            {"email": order.email},
        )
        assert status_response.status_code == status.HTTP_200_OK
        assert status_response.data["status"] == "pending"

    def test_create_refund_reject_unpaid_order(self):
        order = self._create_pending_order()
        response = self.client.post(
            f"/api/orders/{order.id}/refund/create/",
            {"reason": "Unpaid order should fail", "email": order.email},
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Only paid orders can request a refund."

    def test_confirm_refund_updates_order(self):
        order = self._create_paid_order()
        create_response = self.client.post(
            f"/api/orders/{order.id}/refund/create/",
            {"reason": "Need refund", "email": order.email},
            format="json",
        )
        out_refund_no = create_response.data["out_refund_no"]

        confirm_response = self.client.post(
            f"/api/orders/{order.id}/refund/confirm/",
            {"out_refund_no": out_refund_no, "email": order.email},
            format="json",
        )
        assert confirm_response.status_code == status.HTTP_200_OK
        assert confirm_response.data["status"] == "success"

        order.refresh_from_db()
        assert order.paid is False
        assert order.status == Order.STATUS_PAID
        assert "Refund completed" in order.status_note
        assert order.status_history.last().note == order.status_note

        status_response = self.client.get(
            f"/api/orders/{order.id}/refund/status/",
            {"email": order.email},
        )
        assert status_response.status_code == status.HTTP_200_OK
        assert status_response.data["status"] == "success"

        payment_status = self.client.get(
            f"/api/orders/{order.id}/wechat-pay/status/",
            {"email": order.email},
        )
        assert payment_status.status_code == status.HTTP_200_OK
        assert payment_status.data["status"] == "refunded"

    def test_confirm_refund_reject_invalid_refund_no(self):
        order = self._create_paid_order()
        self.client.post(
            f"/api/orders/{order.id}/refund/create/",
            {"reason": "Need refund", "email": order.email},
            format="json",
        )
        response = self.client.post(
            f"/api/orders/{order.id}/refund/confirm/",
            {"out_refund_no": "INVALID", "email": order.email},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Invalid refund transaction number."

    def test_create_return_request_success(self):
        order = self._create_delivered_order()
        response = self.client.post(
            f"/api/orders/{order.id}/returns/",
            {"reason": "Damaged package", "details": "Box was broken.", "email": order.email},
            format="json",
        )
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == ReturnRequest.STATUS_REQUESTED
        assert response.data["order_id"] == order.id
        assert response.data["available_next_statuses"] == [
            {
                "value": ReturnRequest.STATUS_REVIEWING,
                "label": "Reviewing",
            },
            {
                "value": ReturnRequest.STATUS_CANCELLED,
                "label": "Cancelled",
            },
        ]
        assert ReturnRequest.objects.count() == 1
        assert ReturnStatusHistory.objects.count() == 1
        assert (
            ReturnStatusHistory.objects.first().status == ReturnRequest.STATUS_REQUESTED
        )

        tracking_response = self.client.get(
            f"/api/orders/{order.id}/tracking/", {"email": order.email}
        )
        assert tracking_response.status_code == status.HTTP_200_OK
        assert len(tracking_response.data["return_requests"]) == 1

    def test_create_return_request_reject_non_delivered_order(self):
        order = Order.objects.create(**self.order_payload, status=Order.STATUS_SHIPPED)
        OrderItem.objects.create(
            order=order, product=self.product, price="99.00", quantity=1
        )

        response = self.client.post(
            f"/api/orders/{order.id}/returns/",
            {"reason": "No need", "details": "", "email": order.email},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.data["detail"]
            == "Returns can only be requested for delivered orders."
        )

    def test_create_return_request_reject_when_active_exists(self):
        order = self._create_delivered_order()
        first_response = self.client.post(
            f"/api/orders/{order.id}/returns/",
            {"reason": "Wrong color", "details": "", "email": order.email},
            format="json",
        )
        assert first_response.status_code == status.HTTP_201_CREATED

        second_response = self.client.post(
            f"/api/orders/{order.id}/returns/",
            {"reason": "Another reason", "details": "", "email": order.email},
            format="json",
        )
        assert second_response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            second_response.data["detail"]
            == "There is already an active return request for this order."
        )

    def test_list_returns_by_order_and_email(self):
        delivered_order = self._create_delivered_order()
        other_order = Order.objects.create(
            first_name="Alice",
            last_name="Lee",
            email="alice@example.com",
            address="Road 1",
            postal_code="20000",
            city="Shanghai",
            status=Order.STATUS_DELIVERED,
            paid=True,
        )
        OrderItem.objects.create(
            order=other_order, product=self.other_product, price="49.00", quantity=1
        )

        self.client.post(
            f"/api/orders/{delivered_order.id}/returns/",
            {"reason": "Package opened", "details": "", "email": delivered_order.email},
            format="json",
        )
        self.client.post(
            f"/api/orders/{other_order.id}/returns/",
            {"reason": "Not as expected", "details": "", "email": other_order.email},
            format="json",
        )

        by_order_response = self.client.get(
            f"/api/orders/{delivered_order.id}/returns/",
            {"email": delivered_order.email},
        )
        assert by_order_response.status_code == status.HTTP_200_OK
        assert len(by_order_response.data) == 1
        assert by_order_response.data[0]["order_id"] == delivered_order.id

        by_email_response = self.client.get(
            "/api/orders/returns/?email=alice@example.com"
        )
        assert by_email_response.status_code == status.HTTP_200_OK
        assert len(by_email_response.data) == 1
        assert by_email_response.data[0]["order_id"] == other_order.id

    def test_update_return_status(self):
        order = self._create_delivered_order()
        create_response = self.client.post(
            f"/api/orders/{order.id}/returns/",
            {"reason": "Damaged package", "details": "Outer shell cracked.", "email": order.email},
            format="json",
        )
        return_id = create_response.data["id"]
        self.client.force_login(self.admin_user)

        update_response = self.client.post(
            f"/api/orders/returns/{return_id}/status/",
            {"status": ReturnRequest.STATUS_REVIEWING, "note": "Under review"},
            format="json",
        )
        assert update_response.status_code == status.HTTP_200_OK
        assert update_response.data["status"] == ReturnRequest.STATUS_REVIEWING
        assert update_response.data["status_note"] == "Under review"

        return_request = ReturnRequest.objects.get(id=return_id)
        assert return_request.status == ReturnRequest.STATUS_REVIEWING
        assert return_request.status_history.count() == 2
        assert (
            return_request.status_history.last().status == ReturnRequest.STATUS_REVIEWING
        )

    def test_update_return_status_reject_invalid_transition(self):
        order = self._create_delivered_order()
        create_response = self.client.post(
            f"/api/orders/{order.id}/returns/",
            {"reason": "Size mismatch", "details": "", "email": order.email},
            format="json",
        )
        return_id = create_response.data["id"]
        self.client.force_login(self.admin_user)

        invalid_response = self.client.post(
            f"/api/orders/returns/{return_id}/status/",
            {"status": ReturnRequest.STATUS_COMPLETED, "note": "Skip receiving"},
            format="json",
        )
        assert invalid_response.status_code == status.HTTP_400_BAD_REQUEST
        assert "status" in invalid_response.data

    def test_return_flow_contains_requested_reviewing_completed(self):
        order = self._create_delivered_order()
        create_response = self.client.post(
            f"/api/orders/{order.id}/returns/",
            {"reason": "Screen issue", "details": "", "email": order.email},
            format="json",
        )
        return_id = create_response.data["id"]
        self.client.force_login(self.admin_user)

        reviewing_response = self.client.post(
            f"/api/orders/returns/{return_id}/status/",
            {"status": ReturnRequest.STATUS_REVIEWING, "note": "Review started"},
            format="json",
        )
        assert reviewing_response.status_code == status.HTTP_200_OK
        assert reviewing_response.data["status"] == ReturnRequest.STATUS_REVIEWING

        approved_response = self.client.post(
            f"/api/orders/returns/{return_id}/status/",
            {"status": ReturnRequest.STATUS_APPROVED, "note": "Review passed"},
            format="json",
        )
        assert approved_response.status_code == status.HTTP_200_OK

        received_response = self.client.post(
            f"/api/orders/returns/{return_id}/status/",
            {"status": ReturnRequest.STATUS_RECEIVED, "note": "Warehouse received"},
            format="json",
        )
        assert received_response.status_code == status.HTTP_200_OK

        completed_response = self.client.post(
            f"/api/orders/returns/{return_id}/status/",
            {"status": ReturnRequest.STATUS_COMPLETED, "note": "Return completed"},
            format="json",
        )
        assert completed_response.status_code == status.HTTP_200_OK
        assert completed_response.data["status"] == ReturnRequest.STATUS_COMPLETED

        history_statuses = [
            entry["status"] for entry in completed_response.data["status_history"]
        ]
        assert ReturnRequest.STATUS_REQUESTED in history_statuses
        assert ReturnRequest.STATUS_REVIEWING in history_statuses
        assert ReturnRequest.STATUS_COMPLETED in history_statuses

class OrderAccessControlTests(OrderApiTests):
    def test_anonymous_order_list_requires_email(self):
        Order.objects.create(**self.order_payload)
        response = self.client.get("/api/orders/")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "email" in response.data

    def test_admin_order_list_returns_all(self):
        Order.objects.create(**self.order_payload)
        self.client.force_login(self.admin_user)
        response = self.client.get("/api/orders/")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 1

    def test_order_detail_requires_email_proof(self):
        order = Order.objects.create(**self.order_payload)

        missing = self.client.get(f"/api/orders/{order.id}/")
        assert missing.status_code == status.HTTP_404_NOT_FOUND
        assert missing.data["detail"] == "Not Found"

        wrong = self.client.get(f"/api/orders/{order.id}/", {"email": "eve@evil.com"})
        assert wrong.status_code == status.HTTP_404_NOT_FOUND

    def test_order_detail_does_not_leak_id_existence(self):
        # Enumeration oracle guard: for an anonymous caller without a proof,
        # an existing id and a nonexistent id must be indistinguishable.
        order = Order.objects.create(**self.order_payload)

        existing = self.client.get(f"/api/orders/{order.id}/")
        absent = self.client.get(f"/api/orders/{order.id + 100000}/")

        assert existing.status_code == status.HTTP_404_NOT_FOUND
        assert absent.status_code == status.HTTP_404_NOT_FOUND
        assert existing.data == absent.data

    def test_order_update_status_requires_admin(self):
        order = Order.objects.create(**self.order_payload)

        anonymous = self.client.post(
            f"/api/orders/{order.id}/status/",
            {"status": Order.STATUS_PAID, "note": "hijack"},
            format="json",
        )
        assert anonymous.status_code == status.HTTP_401_UNAUTHORIZED

        normal_user = User.objects.create_user(
            username="notstaff", email="notstaff@example.com", password="Not12345" + "!"
        )
        self.client.force_login(normal_user)
        forbidden = self.client.post(
            f"/api/orders/{order.id}/status/",
            {"status": Order.STATUS_PAID, "note": "hijack"},
            format="json",
        )
        assert forbidden.status_code == status.HTTP_403_FORBIDDEN

        order.refresh_from_db()
        assert order.status == Order.STATUS_PENDING
        assert order.paid is False

    def test_wechat_pay_confirm_requires_email(self):
        order = self._create_pending_order()
        create_response = self.client.post(
            f"/api/orders/{order.id}/wechat-pay/create/",
            {"email": order.email},
            format="json",
        )
        out_trade_no = create_response.data["out_trade_no"]

        response = self.client.post(
            f"/api/orders/{order.id}/wechat-pay/confirm/",
            {"out_trade_no": out_trade_no},
            format="json",
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND
        order.refresh_from_db()
        assert order.paid is False

    def test_refund_confirm_requires_email_proof(self):
        order = self._create_paid_order()
        create_response = self.client.post(
            f"/api/orders/{order.id}/refund/create/",
            {"reason": "Need refund", "email": order.email},
            format="json",
        )
        out_refund_no = create_response.data["out_refund_no"]

        response = self.client.post(
            f"/api/orders/{order.id}/refund/confirm/",
            {"out_refund_no": out_refund_no, "email": "eve@evil.com"},
            format="json",
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND
        order.refresh_from_db()
        assert order.paid is True

    def test_return_status_update_requires_admin(self):
        order = self._create_delivered_order()
        create_response = self.client.post(
            f"/api/orders/{order.id}/returns/",
            {"reason": "Damaged", "details": "", "email": order.email},
            format="json",
        )
        return_id = create_response.data["id"]

        response = self.client.post(
            f"/api/orders/returns/{return_id}/status/",
            {"status": ReturnRequest.STATUS_REVIEWING, "note": "nope"},
            format="json",
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_coupon_usage_limit_enforced(self):
        Coupon.objects.create(
            code="ONCE10",
            discount_type=Coupon.DISCOUNT_TYPE_FIXED,
            discount_value="10.00",
            min_order_amount="0.00",
            active=True,
            usage_limit=1,
        )

        self._set_cart({str(self.product.id): {"quantity": 1, "price": "99.00"}})
        first = self.client.post(
            "/api/orders/create/",
            {**self.order_payload, "coupon_code": "ONCE10"},
            format="json",
        )
        assert first.status_code == status.HTTP_201_CREATED

        self._set_cart({str(self.product.id): {"quantity": 1, "price": "99.00"}})
        second = self.client.post(
            "/api/orders/create/",
            {**self.order_payload, "coupon_code": "ONCE10"},
            format="json",
        )
        assert second.status_code == status.HTTP_400_BAD_REQUEST
        assert second.data["detail"] == "Coupon usage limit has been reached."
        assert Coupon.objects.get(code="ONCE10").used_count == 1

    def test_coupon_limit_enforced_by_conditional_update_not_row_lock(self):
        # The default backend (SQLite) reports has_select_for_update=False, so
        # a SELECT ... FOR UPDATE guard would be a silent no-op and allow
        # overselling. order_create instead relies on an atomic conditional
        # UPDATE; prove the WHERE clause alone caps usage at the limit.
        from django.db import connection

        assert connection.features.has_select_for_update is False

        coupon = Coupon.objects.create(
            code="RACE10",
            discount_type=Coupon.DISCOUNT_TYPE_FIXED,
            discount_value="10.00",
            min_order_amount="0.00",
            active=True,
            usage_limit=1,
        )

        first = (
            Coupon.objects.filter(id=coupon.id, used_count__lt=F("usage_limit"))
            .update(used_count=F("used_count") + 1)
        )
        assert first == 1

        second = (
            Coupon.objects.filter(id=coupon.id, used_count__lt=F("usage_limit"))
            .update(used_count=F("used_count") + 1)
        )
        assert second == 0
        assert Coupon.objects.get(id=coupon.id).used_count == 1

    def test_order_create_rejects_unavailable_product(self):
        self.product.available = False
        self.product.save(update_fields=["available"])
        self._set_cart({str(self.product.id): {"quantity": 1, "price": "99.00"}})

        response = self.client.post(
            "/api/orders/create/", self.order_payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "no longer available" in response.data["detail"]
        assert Order.objects.count() == 0

    def test_order_create_purges_deleted_product_entries(self):
        product_id = str(self.product.id)
        self._set_cart({product_id: {"quantity": 1, "price": "99.00"}})
        self.product.delete()

        response = self.client.post(
            "/api/orders/create/", self.order_payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Cart is empty."
        assert Order.objects.count() == 0
        assert product_id not in self.client.session.get(settings.CART_SESSION_ID, {})
