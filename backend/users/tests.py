from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class UserRegistrationTests(APITestCase):
    def setUp(self):
        self.url = "/api/auth/register/"
        self.default_payload = {
            "username": "alice",
            "email": "alice@example.com",
            "password": "StrongPass123!",
            "first_name": "Alice",
            "last_name": "Wang",
        }

    def test_register_user_success(self):
        response = self.client.post(self.url, self.default_payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(User.objects.first().username, "alice")

    def test_register_user_reject_duplicate_username(self):
        User.objects.create_user(
            username="alice", email="existing@example.com", password="StrongPass123!"
        )

        payload = {**self.default_payload, "email": "new@example.com"}
        response = self.client.post(self.url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("username", response.data)

    def test_register_user_reject_duplicate_email(self):
        User.objects.create_user(
            username="existing_user",
            email="alice@example.com",
            password="StrongPass123!",
        )

        payload = {**self.default_payload, "username": "alice2"}
        response = self.client.post(self.url, payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("email", response.data)

    def test_register_multiple_users_successfully(self):
        first_payload = self.default_payload
        second_payload = {
            "username": "bob",
            "email": "bob@example.com",
            "password": "AnotherStrong123!",
            "first_name": "Bob",
            "last_name": "Li",
        }

        first_response = self.client.post(self.url, first_payload, format="json")
        second_response = self.client.post(self.url, second_payload, format="json")

        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.count(), 2)
