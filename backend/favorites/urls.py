from django.urls import path

from . import api_views

app_name = "favorites"

urlpatterns = [
    path("", api_views.favorites_detail, name="favorites_detail"),
    path("add/<int:product_id>/", api_views.favorites_add, name="favorites_add"),
    path(
        "remove/<int:product_id>/", api_views.favorites_remove, name="favorites_remove"
    ),
    path(
        "toggle/<int:product_id>/", api_views.favorites_toggle, name="favorites_toggle"
    ),
    path("clear/", api_views.favorites_clear, name="favorites_clear"),
]
