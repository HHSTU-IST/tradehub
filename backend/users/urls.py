from django.urls import path

from . import api_views

app_name = "users"

urlpatterns = [
    path("register/", api_views.register_user, name="register_user"),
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
