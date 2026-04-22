from typing import Any

from common.ninja_helpers import parse_json_body
from ninja import Router
from shop.models import Product

from .cart import Cart

router = Router(tags=["cart"])
API_RESPONSES = {200: Any, 201: Any, 400: Any, 401: Any, 403: Any, 404: Any}


@router.get("/", response=API_RESPONSES)
def cart_detail(request):
    cart = Cart(request)
    items = []
    for item in cart:
        image_url = None
        if item["product"].image:
            image_url = request.build_absolute_uri(item["product"].image.url)

        items.append(
            {
                "id": item["product"].id,
                "product_id": item["product"].id,
                "name": item["product"].name,
                "image": image_url,
                "price": float(item["price"]),
                "quantity": item["quantity"],
                "total_price": float(item["total_price"]),
            }
        )

    return {
        "items": items,
        "total_price": float(cart.get_total_price()),
        "total_quantity": len(cart),
    }


@router.post("/add/{product_id}/", response=API_RESPONSES)
def cart_add(request, product_id: int):
    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    quantity = payload.get("quantity", 1)
    override = payload.get("override", False)
    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        return 400, {"quantity": ["A valid integer is required."]}
    if quantity < 1:
        return 400, {"quantity": ["Ensure this value is greater than or equal to 1."]}
    if not isinstance(override, bool):
        return 400, {"override": ["A valid boolean is required."]}

    try:
        product = Product.objects.get(id=product_id, available=True)
    except Product.DoesNotExist:
        return 404, {"detail": "Product not found."}

    cart = Cart(request)
    cart.add(product=product, quantity=quantity, override_quantity=override)
    return {"message": "Product added to cart"}


@router.post("/remove/{product_id}/", response=API_RESPONSES)
def cart_remove(request, product_id: int):
    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist:
        return 404, {"detail": "Product not found."}

    cart = Cart(request)
    cart.remove(product)
    return {"message": "Product removed from cart"}


@router.post("/clear/", response=API_RESPONSES)
def cart_clear(request):
    cart = Cart(request)
    cart.clear()
    return {"message": "Cart cleared"}
