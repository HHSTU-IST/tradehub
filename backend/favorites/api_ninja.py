from typing import Any

from ninja import Router
from shop.models import Product

from .favorites import Favorites

router = Router(tags=["favorites"])
API_RESPONSES = {200: Any, 201: Any, 400: Any, 401: Any, 403: Any, 404: Any}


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


@router.get("/", response=API_RESPONSES)
def favorites_detail(request):
    favorites = Favorites(request)
    items = [
        _build_product_payload(product, request) for product in favorites.get_products()
    ]
    return {
        "items": items,
        "product_ids": [item["id"] for item in items],
        "total_quantity": len(items),
    }


@router.post("/add/{product_id}/", response=API_RESPONSES)
def favorites_add(request, product_id: int):
    try:
        product = Product.objects.get(id=product_id, available=True)
    except Product.DoesNotExist:
        return 404, {"detail": "Product not found."}

    favorites = Favorites(request)
    favorites.add(product)
    return {
        "message": "Product added to favorites",
        "product_id": product.id,
        "is_favorite": True,
    }


@router.post("/remove/{product_id}/", response=API_RESPONSES)
def favorites_remove(request, product_id: int):
    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist:
        return 404, {"detail": "Product not found."}

    favorites = Favorites(request)
    favorites.remove(product)
    return {
        "message": "Product removed from favorites",
        "product_id": product.id,
        "is_favorite": False,
    }


@router.post("/toggle/{product_id}/", response=API_RESPONSES)
def favorites_toggle(request, product_id: int):
    try:
        product = Product.objects.get(id=product_id, available=True)
    except Product.DoesNotExist:
        return 404, {"detail": "Product not found."}

    favorites = Favorites(request)
    is_favorite = favorites.toggle(product)
    return {
        "message": (
            "Product added to favorites"
            if is_favorite
            else "Product removed from favorites"
        ),
        "product_id": product.id,
        "is_favorite": is_favorite,
    }


@router.post("/clear/", response=API_RESPONSES)
def favorites_clear(request):
    favorites = Favorites(request)
    favorites.clear()
    return {"message": "Favorites cleared"}
