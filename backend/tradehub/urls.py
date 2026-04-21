from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("shop.urls")),
    path("api/", include("shop.api_urls")),
    path("api/cart/", include("cart.urls")),
    path("api/favorites/", include("favorites.urls")),
    path("api/orders/", include("orders.urls")),
    path("api/auth/", include("users.urls")),
]
