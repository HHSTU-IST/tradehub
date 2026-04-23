from datetime import timedelta

from common.http_status import status
from common.testing import APIClient
from django.test import TestCase
from django.utils import timezone
from orders.models import Coupon, Order, OrderItem

from shop.models import Category, Product, ProductComment


class ProductBrowseApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.electronics = Category.objects.create(
            name="Electronics", slug="electronics"
        )
        self.books = Category.objects.create(name="Books", slug="books")

        self.keyboard = Product.objects.create(
            category=self.electronics,
            name="Mechanical Keyboard",
            slug="mechanical-keyboard",
            description="RGB keyboard for gaming",
            price="199.00",
            available=True,
        )
        self.mouse = Product.objects.create(
            category=self.electronics,
            name="Wireless Mouse",
            slug="wireless-mouse",
            description="Ergonomic office mouse",
            price="89.00",
            available=True,
        )
        self.book = Product.objects.create(
            category=self.books,
            name="Django Handbook",
            slug="django-handbook",
            description="Learn Django by building apps",
            price="59.00",
            available=True,
        )
        self.unavailable_product = Product.objects.create(
            category=self.books,
            name="Out of Stock Book",
            slug="out-of-stock-book",
            description="No inventory",
            price="39.00",
            available=False,
        )
        self.public_comment = ProductComment.objects.create(
            product=self.keyboard,
            author_name="Alice",
            rating=5,
            content="Great keyboard!",
            is_public=True,
        )
        ProductComment.objects.create(
            product=self.keyboard,
            author_name="Bob",
            rating=2,
            content="Private moderation comment",
            is_public=False,
        )
        paid_order = Order.objects.create(
            first_name="Paid",
            last_name="Buyer",
            email="paid@example.com",
            address="Paid Street 1",
            postal_code="200000",
            city="Shanghai",
            status=Order.STATUS_PAID,
            paid=True,
        )
        shipped_order = Order.objects.create(
            first_name="Shipped",
            last_name="Buyer",
            email="shipped@example.com",
            address="Shipped Street 2",
            postal_code="200001",
            city="Shanghai",
            status=Order.STATUS_SHIPPED,
            paid=True,
        )
        cancelled_order = Order.objects.create(
            first_name="Cancelled",
            last_name="Buyer",
            email="cancelled@example.com",
            address="Cancelled Street 3",
            postal_code="200002",
            city="Shanghai",
            status=Order.STATUS_CANCELLED,
            paid=False,
        )
        OrderItem.objects.create(
            order=paid_order,
            product=self.keyboard,
            price=self.keyboard.price,
            quantity=3,
        )
        OrderItem.objects.create(
            order=shipped_order,
            product=self.keyboard,
            price=self.keyboard.price,
            quantity=4,
        )
        OrderItem.objects.create(
            order=paid_order, product=self.mouse, price=self.mouse.price, quantity=2
        )
        OrderItem.objects.create(
            order=cancelled_order, product=self.book, price=self.book.price, quantity=9
        )

    def test_list_products_returns_only_available_products(self):
        response = self.client.get("/api/products/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 3
        product_ids = [item["id"] for item in response.data["results"]]
        assert self.keyboard.id in product_ids
        assert self.mouse.id in product_ids
        assert self.book.id in product_ids
        assert self.unavailable_product.id not in product_ids

    def test_filter_products_by_category_slug(self):
        response = self.client.get("/api/products/?category=electronics")
        assert response.status_code == status.HTTP_200_OK
        product_ids = [item["id"] for item in response.data["results"]]
        assert set(product_ids) == {self.keyboard.id, self.mouse.id}

    def test_list_categories_with_available_product_count(self):
        response = self.client.get("/api/categories/")
        assert response.status_code == status.HTTP_200_OK

        category_map = {
            item["slug"]: {"name": item["name"], "product_count": item["product_count"]}
            for item in response.data["results"]
        }

        assert category_map["electronics"]["name"] == "Electronics"
        assert category_map["electronics"]["product_count"] == 2
        assert category_map["books"]["name"] == "Books"
        assert category_map["books"]["product_count"] == 1

    def test_list_products_by_category_action(self):
        response = self.client.get("/api/products/by_category/?category=books")
        assert response.status_code == status.HTTP_200_OK

        product_ids = [item["id"] for item in response.data["results"]]
        assert product_ids == [self.book.id]

    def test_new_arrivals_returns_latest_available_products(self):
        response = self.client.get("/api/products/new-arrivals/?limit=2")
        assert response.status_code == status.HTTP_200_OK
        assert len(response.data) == 2

        product_ids = [item["id"] for item in response.data]
        assert product_ids == [self.book.id, self.mouse.id]
        assert self.unavailable_product.id not in product_ids

    def test_new_arrivals_reject_invalid_limit(self):
        response = self.client.get("/api/products/new-arrivals/?limit=0")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.data["detail"]
            == "Query parameter 'limit' must be between 1 and 50."
        )

    def test_search_products_by_name_or_description(self):
        response = self.client.get("/api/products/?search=django")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 1
        assert response.data["results"][0]["id"] == self.book.id

    def test_search_products_by_category_name(self):
        response = self.client.get("/api/products/?search=electronics")
        assert response.status_code == status.HTTP_200_OK
        product_ids = [item["id"] for item in response.data["results"]]
        assert set(product_ids) == {self.keyboard.id, self.mouse.id}

    def test_search_endpoint_by_keyword(self):
        response = self.client.get("/api/products/search/?q=mouse")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 1
        assert response.data["results"][0]["id"] == self.mouse.id

    def test_search_endpoint_requires_keyword(self):
        response = self.client.get("/api/products/search/")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Query parameter 'q' is required."

    def test_order_products_by_price_desc(self):
        response = self.client.get("/api/products/?ordering=-price")
        assert response.status_code == status.HTTP_200_OK
        prices = [float(item["price"]) for item in response.data["results"]]
        assert prices == sorted(prices, reverse=True)

    def test_filter_products_by_price_range(self):
        response = self.client.get("/api/products/?min_price=80&max_price=100")
        assert response.status_code == status.HTTP_200_OK
        product_ids = [item["id"] for item in response.data["results"]]
        assert product_ids == [self.mouse.id]

    def test_filter_products_reject_invalid_min_price(self):
        response = self.client.get("/api/products/?min_price=invalid")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.data["detail"]
            == "Query parameter 'min_price' must be a valid decimal."
        )

    def test_filter_products_reject_invalid_price_range(self):
        response = self.client.get("/api/products/?min_price=200&max_price=100")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.data["detail"]
            == "Query parameter 'min_price' must be <= 'max_price'."
        )

    def test_order_products_by_sales_desc(self):
        response = self.client.get("/api/products/?ordering=-sold_count")
        assert response.status_code == status.HTTP_200_OK

        product_ids = [item["id"] for item in response.data["results"]]
        sold_counts = [item["sold_count"] for item in response.data["results"]]

        assert product_ids[:3] == [self.keyboard.id, self.mouse.id, self.book.id]
        assert sold_counts[:3] == [7, 2, 0]

    def test_search_products_support_sales_ordering(self):
        response = self.client.get(
            "/api/products/search/?q=electronics&ordering=sold_count"
        )
        assert response.status_code == status.HTTP_200_OK

        product_ids = [item["id"] for item in response.data["results"]]
        sold_counts = [item["sold_count"] for item in response.data["results"]]

        assert product_ids == [self.mouse.id, self.keyboard.id]
        assert sold_counts == [2, 7]

    def test_search_products_support_price_filtering(self):
        response = self.client.get("/api/products/search/?q=electronics&max_price=100")
        assert response.status_code == status.HTTP_200_OK
        product_ids = [item["id"] for item in response.data["results"]]
        assert product_ids == [self.mouse.id]

    def test_filter_products_coupon_eligible_true(self):
        now = timezone.now()
        Coupon.objects.create(
            code="SAVE100",
            discount_type=Coupon.DISCOUNT_TYPE_FIXED,
            discount_value="10.00",
            min_order_amount="100.00",
            active=True,
            valid_from=now - timedelta(days=1),
            valid_to=now + timedelta(days=1),
        )

        response = self.client.get("/api/products/?coupon_eligible=true")
        assert response.status_code == status.HTTP_200_OK
        product_ids = [item["id"] for item in response.data["results"]]
        assert product_ids == [self.keyboard.id]

    def test_filter_products_coupon_eligible_false(self):
        now = timezone.now()
        Coupon.objects.create(
            code="SAVE100",
            discount_type=Coupon.DISCOUNT_TYPE_FIXED,
            discount_value="10.00",
            min_order_amount="100.00",
            active=True,
            valid_from=now - timedelta(days=1),
            valid_to=now + timedelta(days=1),
        )

        response = self.client.get("/api/products/?coupon_eligible=false")
        assert response.status_code == status.HTTP_200_OK
        product_ids = [item["id"] for item in response.data["results"]]
        assert set(product_ids) == {self.mouse.id, self.book.id}

    def test_filter_products_reject_invalid_coupon_eligible(self):
        response = self.client.get("/api/products/?coupon_eligible=maybe")
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.data["detail"]
            == "Query parameter 'coupon_eligible' must be a boolean (true/false)."
        )

    def test_product_detail_endpoint(self):
        success_response = self.client.get(f"/api/products/{self.keyboard.id}/")
        assert success_response.status_code == status.HTTP_200_OK
        assert success_response.data["id"] == self.keyboard.id
        assert success_response.data["name"] == "Mechanical Keyboard"
        assert success_response.data["category_name"] == "Electronics"
        assert float(success_response.data["price"]) == 199.0
        assert success_response.data["comment_count"] == 1
        assert float(success_response.data["average_rating"]) == 5.0

        not_found_response = self.client.get(
            f"/api/products/{self.unavailable_product.id}/"
        )
        assert not_found_response.status_code == status.HTTP_404_NOT_FOUND

    def test_product_list_pagination(self):
        for index in range(25):
            Product.objects.create(
                category=self.electronics,
                name=f"Extra Product {index}",
                slug=f"extra-product-{index}",
                description="Extra test product",
                price="9.99",
                available=True,
            )

        page_one = self.client.get("/api/products/")
        page_two = self.client.get("/api/products/?page=2")

        assert page_one.status_code == status.HTTP_200_OK
        assert page_two.status_code == status.HTTP_200_OK
        assert page_one.data["count"] == 28
        assert len(page_one.data["results"]) == 20
        assert page_one.data["next"] is not None
        assert page_two.data["previous"] is not None

    def test_product_comments_list_returns_only_public_comments(self):
        response = self.client.get(f"/api/products/{self.keyboard.id}/comments/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["count"] == 1
        assert response.data["results"][0]["author_name"] == "Alice"
        assert response.data["results"][0]["content"] == "Great keyboard!"

    def test_create_product_comment(self):
        payload = {
            "author_name": "Charlie",
            "rating": 4,
            "content": "Good value for the price.",
        }
        response = self.client.post(
            f"/api/products/{self.keyboard.id}/comments/", payload, format="json"
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["author_name"] == "Charlie"
        assert response.data["rating"] == 4
        assert ProductComment.objects.filter(
            product=self.keyboard, author_name="Charlie"
        ).exists()

    def test_create_product_comment_validation(self):
        payload = {
            "author_name": "David",
            "rating": 6,
            "content": "Invalid rating example.",
        }
        response = self.client.post(
            f"/api/products/{self.keyboard.id}/comments/", payload, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "rating" in response.data

    def test_comments_endpoint_returns_404_for_unavailable_product(self):
        response = self.client.get(
            f"/api/products/{self.unavailable_product.id}/comments/"
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND
