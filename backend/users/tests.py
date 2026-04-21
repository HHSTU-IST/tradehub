from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from users.api_views import _session_cache_key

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

        assert response.status_code == status.HTTP_201_CREATED
        assert User.objects.count() == 1
        assert User.objects.first().username == "alice"

    def test_register_user_reject_duplicate_username(self):
        User.objects.create_user(
            username="alice",
            email="existing@example.com",
            password=self.default_payload["password"],
        )

        payload = {**self.default_payload, "email": "new@example.com"}
        response = self.client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "username" in response.data

    def test_register_user_reject_duplicate_email(self):
        User.objects.create_user(
            username="existing_user",
            email="alice@example.com",
            password=self.default_payload["password"],
        )

        payload = {**self.default_payload, "username": "alice2"}
        response = self.client.post(self.url, payload, format="json")

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "email" in response.data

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

        assert first_response.status_code == status.HTTP_201_CREATED
        assert second_response.status_code == status.HTTP_201_CREATED
        assert User.objects.count() == 2


class ScanLoginTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.scanner_credential = "ScanLoginPass123!"
        self.user = User.objects.create_user(
            username="scanner",
            email="scanner@example.com",
            password=self.scanner_credential,
            first_name="Scan",
            last_name="User",
        )

    def _create_scan_session(self):
        response = self.client.post("/api/auth/scan-login/session/", {}, format="json")
        assert response.status_code == status.HTTP_201_CREATED
        return response.data["session_id"]

    def test_create_scan_login_session(self):
        response = self.client.post("/api/auth/scan-login/session/", {}, format="json")
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["status"] == "pending"
        assert "session_id" in response.data
        assert "expires_at" in response.data

    def test_confirm_scan_login_reject_invalid_credentials(self):
        session_id = self._create_scan_session()
        response = self.client.post(
            "/api/auth/scan-login/confirm/",
            {
                "session_id": session_id,
                "username": "scanner",
                "password": "wrong-password",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Invalid username or password."

    def test_scan_login_success_flow(self):
        session_id = self._create_scan_session()

        confirm_response = self.client.post(
            "/api/auth/scan-login/confirm/",
            {
                "session_id": session_id,
                "username": "scanner",
                "password": self.scanner_credential,
            },
            format="json",
        )
        assert confirm_response.status_code == status.HTTP_200_OK
        assert confirm_response.data["status"] == "confirmed"

        status_response = self.client.get(f"/api/auth/scan-login/status/{session_id}/")
        assert status_response.status_code == status.HTTP_200_OK
        assert status_response.data["status"] == "confirmed"
        assert status_response.data["login_ticket"] is not None

        complete_response = self.client.post(
            "/api/auth/scan-login/complete/",
            {
                "session_id": session_id,
                "login_ticket": status_response.data["login_ticket"],
            },
            format="json",
        )
        assert complete_response.status_code == status.HTTP_200_OK
        assert complete_response.data["status"] == "consumed"
        assert complete_response.data["user"]["username"] == "scanner"

        session = self.client.session
        assert session.get("_auth_user_id") == str(self.user.id)

    def test_scan_login_reject_invalid_ticket(self):
        session_id = self._create_scan_session()
        self.client.post(
            "/api/auth/scan-login/confirm/",
            {
                "session_id": session_id,
                "username": "scanner",
                "password": self.scanner_credential,
            },
            format="json",
        )

        response = self.client.post(
            "/api/auth/scan-login/complete/",
            {"session_id": session_id, "login_ticket": "invalid-ticket"},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Invalid login ticket."

    def test_scan_login_expired_session(self):
        session_id = self._create_scan_session()
        key = _session_cache_key(session_id)
        payload = cache.get(key)
        payload["expires_at"] = timezone.now() - timedelta(seconds=1)
        cache.set(key, payload, 60)

        status_response = self.client.get(f"/api/auth/scan-login/status/{session_id}/")
        assert status_response.status_code == status.HTTP_200_OK
        assert status_response.data["status"] == "expired"

        confirm_response = self.client.post(
            "/api/auth/scan-login/confirm/",
            {
                "session_id": session_id,
                "username": "scanner",
                "password": self.scanner_credential,
            },
            format="json",
        )
        assert confirm_response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Current session status is 'expired'" in confirm_response.data["detail"]
