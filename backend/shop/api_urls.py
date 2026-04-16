from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import api_views

router = DefaultRouter()
router.register(r"categories", api_views.CategoryViewSet)
router.register(r"products", api_views.ProductViewSet)

app_name = "shop"
urlpatterns = [path("api/", include(router.urls))]
