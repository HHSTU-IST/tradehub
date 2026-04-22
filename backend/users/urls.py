from django.urls import path

from . import api_views

app_name = "users"

urlpatterns = [
    path("register/", api_views.register_user, name="register_user"),
    path("logout/", api_views.user_logout, name="user_logout"),
    path("admin/login/", api_views.admin_login, name="admin_login"),
    path("admin/status/", api_views.admin_status, name="admin_status"),
    path("admin/logout/", api_views.admin_logout, name="admin_logout"),
    path("profile/", api_views.profile_detail, name="profile_detail"),
    path("profile/update/", api_views.profile_update, name="profile_update"),
    path(
        "addresses/",
        api_views.shipping_address_list_create,
        name="shipping_address_list_create",
    ),
    path(
        "addresses/<int:address_id>/update/",
        api_views.shipping_address_update,
        name="shipping_address_update",
    ),
    path(
        "addresses/<int:address_id>/delete/",
        api_views.shipping_address_delete,
        name="shipping_address_delete",
    ),
    path(
        "addresses/<int:address_id>/default/",
        api_views.shipping_address_set_default,
        name="shipping_address_set_default",
    ),
    path(
        "scan-login/session/",
        api_views.create_scan_login_session,
        name="create_scan_login_session",
    ),
    path(
        "scan-login/status/<uuid:session_id>/",
        api_views.scan_login_status,
        name="scan_login_status",
    ),
    path("scan-login/confirm/", api_views.confirm_scan_login, name="confirm_scan_login"),
    path(
        "scan-login/complete/",
        api_views.complete_scan_login,
        name="complete_scan_login",
    ),
]
