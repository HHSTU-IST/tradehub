from django.urls import path

from . import api_views

app_name = "cart"

urlpatterns = [
    path("", api_views.cart_detail, name="cart_detail"),
    path("add/<int:product_id>/", api_views.cart_add, name="cart_add"),
    path("remove/<int:product_id>/", api_views.cart_remove, name="cart_remove"),
    path("clear/", api_views.cart_clear, name="cart_clear"),
]
