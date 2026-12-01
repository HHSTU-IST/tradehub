from datetime import timedelta

from common.http_status import status
from common.testing import APITestCase
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.utils import timezone
from orders.models import Order

from users.api_ninja import _session_cache_key
from users.models import ShippingAddress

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


class AdminLoginTests(APITestCase):
    def setUp(self):
        self.admin_password = "Admin" + "Pass123!"
        self.user_password = "Normal" + "Pass123!"
        self.admin_user = User.objects.create_user(
            username="admin_user",
            email="admin@example.com",
            password=self.admin_password,
            is_staff=True,
            is_superuser=True,
        )
        self.normal_user = User.objects.create_user(
            username="normal_user",
            email="normal@example.com",
            password=self.user_password,
            is_staff=False,
        )

    def test_admin_login_success(self):
        response = self.client.post(
            "/api/auth/admin/login/",
            {"username": self.admin_user.username, "password": self.admin_password},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["admin"]["username"] == self.admin_user.username
        assert response.data["admin"]["is_staff"] is True
        assert self.client.session.get("_auth_user_id") == str(self.admin_user.id)

    def test_admin_login_reject_non_staff_user(self):
        response = self.client.post(
            "/api/auth/admin/login/",
            {"username": self.normal_user.username, "password": self.user_password},
            format="json",
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.data["detail"] == "Admin access required."

    def test_admin_login_reject_invalid_password(self):
        response = self.client.post(
            "/api/auth/admin/login/",
            {"username": self.admin_user.username, "password": "wrong-password"},
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Invalid username or password."

    def test_admin_status_after_login(self):
        self.client.post(
            "/api/auth/admin/login/",
            {"username": self.admin_user.username, "password": self.admin_password},
            format="json",
        )

        status_response = self.client.get("/api/auth/admin/status/")
        assert status_response.status_code == status.HTTP_200_OK
        assert status_response.data["authenticated"] is True
        assert status_response.data["admin"]["username"] == self.admin_user.username

    def test_admin_logout(self):
        self.client.post(
            "/api/auth/admin/login/",
            {"username": self.admin_user.username, "password": self.admin_password},
            format="json",
        )

        logout_response = self.client.post("/api/auth/admin/logout/", {}, format="json")
        assert logout_response.status_code == status.HTTP_200_OK
        assert self.client.session.get("_auth_user_id") is None

        status_response = self.client.get("/api/auth/admin/status/")
        assert status_response.status_code == status.HTTP_200_OK
        assert status_response.data["authenticated"] is False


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
        response = self.client.post(
            "/api/auth/scan-login/session/", {"provider": "wechat"}, format="json"
        )
        assert response.status_code == status.HTTP_201_CREATED
        return response.data["session_id"], response.data["poll_token"]

    def test_create_scan_login_session(self):
        response = self.client.post(
            "/api/auth/scan-login/session/", {"provider": "wechat"}, format="json"
        )
        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["provider"] == "wechat"
        assert response.data["status"] == "pending"
        assert "session_id" in response.data
        assert "expires_at" in response.data
        assert response.data["poll_token"]

    def test_create_scan_login_session_reject_non_wechat_provider(self):
        response = self.client.post(
            "/api/auth/scan-login/session/", {"provider": "alipay"}, format="json"
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "provider" in response.data

    def test_confirm_scan_login_reject_invalid_credentials(self):
        session_id, _ = self._create_scan_session()
        response = self.client.post(
            "/api/auth/scan-login/confirm/",
            {
                "session_id": session_id,
                "provider": "wechat",
                "username": "scanner",
                "password": "wrong-password",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Invalid username or password."

    def test_scan_login_success_flow(self):
        session_id, poll_token = self._create_scan_session()

        confirm_response = self.client.post(
            "/api/auth/scan-login/confirm/",
            {
                "session_id": session_id,
                "provider": "wechat",
                "username": "scanner",
                "password": self.scanner_credential,
            },
            format="json",
        )
        assert confirm_response.status_code == status.HTTP_200_OK
        assert confirm_response.data["status"] == "confirmed"

        status_response = self.client.get(
            f"/api/auth/scan-login/status/{session_id}/",
            {"poll_token": poll_token},
        )
        assert status_response.status_code == status.HTTP_200_OK
        assert status_response.data["status"] == "confirmed"
        assert status_response.data["login_ticket"] is not None

        complete_response = self.client.post(
            "/api/auth/scan-login/complete/",
            {
                "session_id": session_id,
                "provider": "wechat",
                "login_ticket": status_response.data["login_ticket"],
            },
            format="json",
        )
        assert complete_response.status_code == status.HTTP_200_OK
        assert complete_response.data["status"] == "consumed"
        assert complete_response.data["user"]["username"] == "scanner"

        session = self.client.session
        assert session.get("_auth_user_id") == str(self.user.id)

    def test_scan_login_status_hides_ticket_without_poll_token(self):
        session_id, _ = self._create_scan_session()
        self.client.post(
            "/api/auth/scan-login/confirm/",
            {
                "session_id": session_id,
                "provider": "wechat",
                "username": "scanner",
                "password": self.scanner_credential,
            },
            format="json",
        )

        no_token = self.client.get(f"/api/auth/scan-login/status/{session_id}/")
        assert no_token.status_code == status.HTTP_200_OK
        assert no_token.data["status"] == "confirmed"
        assert no_token.data["login_ticket"] is None

        wrong_token = self.client.get(
            f"/api/auth/scan-login/status/{session_id}/",
            {"poll_token": "not-the-real-token"},
        )
        assert wrong_token.status_code == status.HTTP_200_OK
        assert wrong_token.data["login_ticket"] is None

    def test_scan_login_reject_invalid_ticket(self):
        session_id, _ = self._create_scan_session()
        self.client.post(
            "/api/auth/scan-login/confirm/",
            {
                "session_id": session_id,
                "provider": "wechat",
                "username": "scanner",
                "password": self.scanner_credential,
            },
            format="json",
        )

        response = self.client.post(
            "/api/auth/scan-login/complete/",
            {
                "session_id": session_id,
                "provider": "wechat",
                "login_ticket": "invalid-ticket",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["detail"] == "Invalid login ticket."

    def test_confirm_scan_login_reject_non_wechat_provider(self):
        session_id, _ = self._create_scan_session()
        response = self.client.post(
            "/api/auth/scan-login/confirm/",
            {
                "session_id": session_id,
                "provider": "alipay",
                "username": "scanner",
                "password": self.scanner_credential,
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "provider" in response.data

    def test_scan_login_expired_session(self):
        session_id, _ = self._create_scan_session()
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
                "provider": "wechat",
                "username": "scanner",
                "password": self.scanner_credential,
            },
            format="json",
        )
        assert confirm_response.status_code == status.HTTP_400_BAD_REQUEST
        assert "Current session status is 'expired'" in confirm_response.data["detail"]


class UserLogoutTests(APITestCase):
    def setUp(self):
        self.logout_credential = "Logout" + "Pass123!"
        self.user = User.objects.create_user(
            username="logout_user",
            email="logout@example.com",
            password=self.logout_credential,
        )

    def test_logout_success_with_active_session(self):
        self.client.force_login(self.user)
        assert self.client.session.get("_auth_user_id") == str(self.user.id)

        response = self.client.post("/api/auth/logout/", {}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["message"] == "Logout successful."
        assert response.data["username"] == self.user.username
        assert self.client.session.get("_auth_user_id") is None

    def test_logout_without_active_session(self):
        response = self.client.post("/api/auth/logout/", {}, format="json")

        assert response.status_code == status.HTTP_200_OK
        assert response.data["message"] == "No active login session."
        assert self.client.session.get("_auth_user_id") is None


class UserProfileTests(APITestCase):
    def setUp(self):
        self.profile_credential = "Profile" + "Pass123!"
        self.user = User.objects.create_user(
            username="profile_user",
            email="profile@example.com",
            password=self.profile_credential,
            first_name="Profile",
            last_name="Owner",
        )
        Order.objects.create(
            first_name="Profile",
            last_name="Owner",
            email=self.user.email,
            address="Street 1",
            postal_code="10000",
            city="Shanghai",
            status=Order.STATUS_PENDING,
            paid=False,
        )
        Order.objects.create(
            first_name="Profile",
            last_name="Owner",
            email=self.user.email,
            address="Street 2",
            postal_code="10001",
            city="Shanghai",
            status=Order.STATUS_PAID,
            paid=True,
        )

    def test_get_profile_success(self):
        response = self.client.post(
            "/api/auth/profile/",
            {"username": self.user.username, "current_password": self.profile_credential},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["user"]["username"] == self.user.username
        assert response.data["user"]["stats"]["order_count"] == 2
        assert response.data["user"]["stats"]["paid_order_count"] == 1

    def test_get_profile_reject_missing_password(self):
        response = self.client.post(
            "/api/auth/profile/", {"username": self.user.username}, format="json"
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.data["detail"] == "Authentication required."

    def test_get_profile_reject_wrong_password(self):
        response = self.client.post(
            "/api/auth/profile/",
            {"username": self.user.username, "current_password": "wrong-password"},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["current_password"][0] == "Current password is incorrect."

    def test_get_profile_success_for_logged_in_owner(self):
        self.client.force_login(self.user)
        response = self.client.post(
            "/api/auth/profile/", {"username": self.user.username}, format="json"
        )
        assert response.status_code == status.HTTP_200_OK
        assert response.data["user"]["username"] == self.user.username

    def test_get_profile_not_found(self):
        response = self.client.post(
            "/api/auth/profile/", {"username": "not_exist_user"}, format="json"
        )
        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.data["detail"] == "User not found."

    def test_update_profile_success(self):
        response = self.client.post(
            "/api/auth/profile/update/",
            {
                "username": self.user.username,
                "current_password": self.profile_credential,
                "first_name": "Updated",
                "last_name": "Name",
                "email": "updated@example.com",
            },
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data["message"] == "Profile updated successfully."

        self.user.refresh_from_db()
        assert self.user.first_name == "Updated"
        assert self.user.last_name == "Name"
        assert self.user.email == "updated@example.com"

    def test_update_profile_reject_invalid_password(self):
        response = self.client.post(
            "/api/auth/profile/update/",
            {
                "username": self.user.username,
                "current_password": "wrong-password",
                "first_name": "Updated",
            },
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["current_password"][0] == "Current password is incorrect."

    def test_update_profile_reject_duplicate_email(self):
        User.objects.create_user(
            username="another_user",
            email="duplicate@example.com",
            password=self.profile_credential,
        )

        response = self.client.post(
            "/api/auth/profile/update/",
            {
                "username": self.user.username,
                "current_password": self.profile_credential,
                "email": "duplicate@example.com",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert (
            response.data["email"][0]
            == "Email is already registered by another account."
        )

    def test_update_profile_reject_blank_email(self):
        response = self.client.post(
            "/api/auth/profile/update/",
            {
                "username": self.user.username,
                "current_password": self.profile_credential,
                "email": "   ",
            },
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["email"][0] == "This field is required."

    def test_update_profile_reject_missing_password(self):
        response = self.client.post(
            "/api/auth/profile/update/",
            {"username": self.user.username, "first_name": "Updated"},
            format="json",
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["current_password"][0] == "This field is required."


class ShippingAddressTests(APITestCase):
    def setUp(self):
        self.password = "Address" + "Pass123!"
        self.user = User.objects.create_user(
            username="address_user", email="address@example.com", password=self.password
        )

    def test_list_addresses(self):
        ShippingAddress.objects.create(
            user=self.user,
            recipient_name="Alice",
            phone="13800000000",
            province="Shanghai",
            city="Shanghai",
            district="Pudong",
            address_line="Road 1",
            is_default=True,
        )

        response = self.client.post(
            "/api/auth/addresses/list/",
            {"username": self.user.username, "current_password": self.password},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        assert len(response.data["addresses"]) == 1
        assert response.data["addresses"][0]["recipient_name"] == "Alice"

    def test_list_addresses_reject_missing_password(self):
        response = self.client.post(
            "/api/auth/addresses/list/",
            {"username": self.user.username},
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["current_password"][0] == "This field is required."

    def test_create_address_auto_default_when_first_address(self):
        response = self.client.post(
            "/api/auth/addresses/",
            {
                "username": self.user.username,
                "current_password": self.password,
                "recipient_name": "Bob",
                "phone": "13900000000",
                "province": "Zhejiang",
                "city": "Hangzhou",
                "district": "Xihu",
                "address_line": "Street 2",
                "postal_code": "310000",
            },
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["address"]["is_default"] is True

    def test_create_default_address_resets_previous_default(self):
        first_address = ShippingAddress.objects.create(
            user=self.user,
            recipient_name="Default 1",
            phone="13800000001",
            province="Shanghai",
            city="Shanghai",
            district="Minhang",
            address_line="No.1",
            is_default=True,
        )

        response = self.client.post(
            "/api/auth/addresses/",
            {
                "username": self.user.username,
                "current_password": self.password,
                "recipient_name": "Default 2",
                "phone": "13800000002",
                "province": "Shanghai",
                "city": "Shanghai",
                "district": "Pudong",
                "address_line": "No.2",
                "is_default": True,
            },
            format="json",
        )

        assert response.status_code == status.HTTP_201_CREATED
        first_address.refresh_from_db()
        assert first_address.is_default is False
        assert response.data["address"]["is_default"] is True

    def test_set_default_address(self):
        first_address = ShippingAddress.objects.create(
            user=self.user,
            recipient_name="Default",
            phone="13800000003",
            province="Shanghai",
            city="Shanghai",
            district="Xuhui",
            address_line="No.3",
            is_default=True,
        )
        second_address = ShippingAddress.objects.create(
            user=self.user,
            recipient_name="Secondary",
            phone="13800000004",
            province="Shanghai",
            city="Shanghai",
            district="Jingan",
            address_line="No.4",
            is_default=False,
        )

        response = self.client.post(
            f"/api/auth/addresses/{second_address.id}/default/",
            {"username": self.user.username, "current_password": self.password},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        first_address.refresh_from_db()
        second_address.refresh_from_db()
        assert first_address.is_default is False
        assert second_address.is_default is True

    def test_delete_default_address_promotes_latest_address(self):
        old_default = ShippingAddress.objects.create(
            user=self.user,
            recipient_name="Default",
            phone="13800000005",
            province="Shanghai",
            city="Shanghai",
            district="Putuo",
            address_line="No.5",
            is_default=True,
        )
        candidate = ShippingAddress.objects.create(
            user=self.user,
            recipient_name="Candidate",
            phone="13800000006",
            province="Shanghai",
            city="Shanghai",
            district="Yangpu",
            address_line="No.6",
            is_default=False,
        )

        response = self.client.post(
            f"/api/auth/addresses/{old_default.id}/delete/",
            {"username": self.user.username, "current_password": self.password},
            format="json",
        )

        assert response.status_code == status.HTTP_200_OK
        candidate.refresh_from_db()
        assert candidate.is_default is True

    def test_update_reject_invalid_password(self):
        address = ShippingAddress.objects.create(
            user=self.user,
            recipient_name="Alice",
            phone="13800000007",
            province="Shanghai",
            city="Shanghai",
            district="Pudong",
            address_line="No.7",
            is_default=True,
        )

        response = self.client.post(
            f"/api/auth/addresses/{address.id}/update/",
            {
                "username": self.user.username,
                "current_password": "wrong-password",
                "recipient_name": "Updated Name",
            },
            format="json",
        )

        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert response.data["current_password"][0] == "Current password is incorrect."
