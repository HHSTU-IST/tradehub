from django.urls import path

from . import api_views

app_name = "cart"
urlpatterns = [
    path("api/cart/", api_views.cart_detail, name="api_cart_detail"),
    path("api/cart/add/", api_views.cart_add, name="api_cart_add"),
    path("api/cart/remove/", api_views.cart_remove, name="api_cart_remove"),
    path("api/cart/clear/", api_views.cart_clear, name="api_cart_clear"),
]
