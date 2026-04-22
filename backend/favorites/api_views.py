from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from shop.models import Product

from .favorites import Favorites


def _build_product_payload(product, request):
    image_url = None
    if product.image:
        image_url = request.build_absolute_uri(product.image.url)

    return {
        "id": product.id,
        "name": product.name,
        "description": product.description,
        "price": float(product.price),
        "image": image_url,
    }


@api_view(["GET"])
@permission_classes([AllowAny])
def favorites_detail(request):
    favorites = Favorites(request)
    items = [
        _build_product_payload(product, request) for product in favorites.get_products()
    ]
    return Response(
        {
            "items": items,
            "product_ids": [item["id"] for item in items],
            "total_quantity": len(items),
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def favorites_add(request, product_id):
    try:
        product = Product.objects.get(id=product_id, available=True)
    except Product.DoesNotExist as exc:
        raise NotFound("Product not found.") from exc

    favorites = Favorites(request)
    favorites.add(product)
    return Response(
        {
            "message": "Product added to favorites",
            "product_id": product.id,
            "is_favorite": True,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def favorites_remove(request, product_id):
    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist as exc:
        raise NotFound("Product not found.") from exc

    favorites = Favorites(request)
    favorites.remove(product)
    return Response(
        {
            "message": "Product removed from favorites",
            "product_id": product.id,
            "is_favorite": False,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def favorites_toggle(request, product_id):
    try:
        product = Product.objects.get(id=product_id, available=True)
    except Product.DoesNotExist as exc:
        raise NotFound("Product not found.") from exc

    favorites = Favorites(request)
    is_favorite = favorites.toggle(product)
    return Response(
        {
            "message": (
                "Product added to favorites"
                if is_favorite
                else "Product removed from favorites"
            ),
            "product_id": product.id,
            "is_favorite": is_favorite,
        },
        status=status.HTTP_200_OK,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def favorites_clear(request):
    favorites = Favorites(request)
    favorites.clear()
    return Response({"message": "Favorites cleared"}, status=status.HTTP_200_OK)
