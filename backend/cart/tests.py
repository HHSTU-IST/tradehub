from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from shop.models import Category, Product


class CartApiTests(TestCase):
    def setUp(self):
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

    def test_add_product_to_cart(self):
        response = self.client.post(
            f"/api/cart/add/{self.product.id}/",
            {"quantity": 2, "override": False},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        detail_response = self.client.get("/api/cart/")
        assert detail_response.status_code == status.HTTP_200_OK
        assert len(detail_response.data["items"]) == 1
        assert detail_response.data["items"][0]["product_id"] == self.product.id
        assert detail_response.data["items"][0]["quantity"] == 2
        assert detail_response.data["total_quantity"] == 2
        assert detail_response.data["total_price"] == 198.0

    def test_add_product_with_override(self):
        self.client.post(
            f"/api/cart/add/{self.product.id}/",
            {"quantity": 1, "override": False},
            format="json",
        )
        self.client.post(
            f"/api/cart/add/{self.product.id}/",
            {"quantity": 5, "override": True},
            format="json",
        )

        detail_response = self.client.get("/api/cart/")
        assert detail_response.data["items"][0]["quantity"] == 5
        assert detail_response.data["total_quantity"] == 5
        assert detail_response.data["total_price"] == 495.0

    def test_remove_product_from_cart(self):
        self.client.post(
            f"/api/cart/add/{self.product.id}/",
            {"quantity": 1, "override": False},
            format="json",
        )
        self.client.post(f"/api/cart/remove/{self.product.id}/", {}, format="json")

        detail_response = self.client.get("/api/cart/")
        assert detail_response.data["items"] == []
        assert detail_response.data["total_quantity"] == 0
        assert detail_response.data["total_price"] == 0.0

    def test_clear_cart(self):
        self.client.post(
            f"/api/cart/add/{self.product.id}/",
            {"quantity": 1, "override": False},
            format="json",
        )
        self.client.post(
            f"/api/cart/add/{self.other_product.id}/",
            {"quantity": 2, "override": False},
            format="json",
        )

        clear_response = self.client.post("/api/cart/clear/", {}, format="json")
        assert clear_response.status_code == status.HTTP_200_OK

        detail_response = self.client.get("/api/cart/")
        assert detail_response.data["items"] == []
        assert detail_response.data["total_quantity"] == 0
        assert detail_response.data["total_price"] == 0.0

    def test_add_unavailable_product_returns_404(self):
        self.product.available = False
        self.product.save(update_fields=["available"])

        response = self.client.post(
            f"/api/cart/add/{self.product.id}/",
            {"quantity": 1, "override": False},
            format="json",
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND
