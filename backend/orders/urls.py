from django.urls import path

from . import api_views

app_name = "orders"

urlpatterns = [
    path("", api_views.order_list, name="order_list"),
    path("create/", api_views.order_create, name="order_create"),
    path("returns/", api_views.return_list, name="return_list"),
    path("returns/<int:return_id>/", api_views.return_detail, name="return_detail"),
    path(
        "returns/<int:return_id>/status/",
        api_views.return_update_status,
        name="return_update_status",
    ),
    path("<int:order_id>/", api_views.order_detail, name="order_detail"),
    path("<int:order_id>/tracking/", api_views.order_tracking, name="order_tracking"),
    path("<int:order_id>/status/", api_views.order_update_status, name="order_update_status"),
    path("<int:order_id>/returns/", api_views.order_returns, name="order_returns"),
    path(
        "<int:order_id>/wechat-pay/create/",
        api_views.wechat_pay_create,
        name="wechat_pay_create",
    ),
    path(
        "<int:order_id>/wechat-pay/status/",
        api_views.wechat_pay_status,
        name="wechat_pay_status",
    ),
    path(
        "<int:order_id>/wechat-pay/confirm/",
        api_views.wechat_pay_confirm,
        name="wechat_pay_confirm",
    ),
    path(
        "<int:order_id>/refund/create/",
        api_views.refund_create,
        name="refund_create",
    ),
    path(
        "<int:order_id>/refund/status/",
        api_views.refund_status,
        name="refund_status",
    ),
    path(
        "<int:order_id>/refund/confirm/",
        api_views.refund_confirm,
        name="refund_confirm",
    ),
]
