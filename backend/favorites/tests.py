from rest_framework import status
from rest_framework.test import APIClient
from django.test import TestCase

from shop.models import Category, Product


class FavoritesApiTests(TestCase):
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

    def test_add_and_list_favorites(self):
        response = self.client.post(f"/api/favorites/add/{self.product.id}/")
        assert response.status_code == status.HTTP_200_OK
        assert response.data["is_favorite"] is True

        detail_response = self.client.get("/api/favorites/")
        assert detail_response.status_code == status.HTTP_200_OK
        assert detail_response.data["total_quantity"] == 1
        assert detail_response.data["product_ids"] == [self.product.id]
        assert detail_response.data["items"][0]["id"] == self.product.id

    def test_add_same_product_twice_keeps_single_favorite(self):
        self.client.post(f"/api/favorites/add/{self.product.id}/")
        self.client.post(f"/api/favorites/add/{self.product.id}/")

        detail_response = self.client.get("/api/favorites/")
        assert detail_response.status_code == status.HTTP_200_OK
        assert detail_response.data["total_quantity"] == 1

    def test_remove_favorite(self):
        self.client.post(f"/api/favorites/add/{self.product.id}/")
        remove_response = self.client.post(f"/api/favorites/remove/{self.product.id}/")

        assert remove_response.status_code == status.HTTP_200_OK
        assert remove_response.data["is_favorite"] is False

        detail_response = self.client.get("/api/favorites/")
        assert detail_response.data["items"] == []
        assert detail_response.data["product_ids"] == []
        assert detail_response.data["total_quantity"] == 0

    def test_toggle_favorite(self):
        add_response = self.client.post(f"/api/favorites/toggle/{self.product.id}/")
        assert add_response.status_code == status.HTTP_200_OK
        assert add_response.data["is_favorite"] is True

        remove_response = self.client.post(f"/api/favorites/toggle/{self.product.id}/")
        assert remove_response.status_code == status.HTTP_200_OK
        assert remove_response.data["is_favorite"] is False

    def test_clear_favorites(self):
        self.client.post(f"/api/favorites/add/{self.product.id}/")
        self.client.post(f"/api/favorites/add/{self.other_product.id}/")

        clear_response = self.client.post("/api/favorites/clear/")
        assert clear_response.status_code == status.HTTP_200_OK

        detail_response = self.client.get("/api/favorites/")
        assert detail_response.data["items"] == []
        assert detail_response.data["total_quantity"] == 0

    def test_add_unavailable_product_returns_404(self):
        self.product.available = False
        self.product.save(update_fields=["available"])

        response = self.client.post(f"/api/favorites/add/{self.product.id}/")
        assert response.status_code == status.HTTP_404_NOT_FOUND
