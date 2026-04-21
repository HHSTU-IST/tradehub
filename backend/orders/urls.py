from django.urls import path

from . import api_views

app_name = "orders"

urlpatterns = [
    path("", api_views.order_list, name="order_list"),
    path("create/", api_views.order_create, name="order_create"),
    path("<int:order_id>/", api_views.order_detail, name="order_detail"),
    path("<int:order_id>/tracking/", api_views.order_tracking, name="order_tracking"),
    path("<int:order_id>/status/", api_views.order_update_status, name="order_update_status"),
]
