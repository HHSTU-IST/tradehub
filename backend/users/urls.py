from django.urls import path

from . import api_views

app_name = "users"

urlpatterns = [
    path("register/", api_views.register_user, name="register_user"),
]
