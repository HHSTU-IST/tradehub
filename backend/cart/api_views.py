from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from shop.models import Product

from .cart import Cart
from .serializers import CartAddProductSerializer


@api_view(["GET"])
@permission_classes([AllowAny])
def cart_detail(request):
    """获取购物车详情"""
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

    return Response(
        {
            "items": items,
            "total_price": float(cart.get_total_price()),
            "total_quantity": len(cart),
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def cart_add(request, product_id):
    """添加商品到购物车"""
    cart = Cart(request)
    serializer = CartAddProductSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    quantity = serializer.validated_data["quantity"]
    override = serializer.validated_data["override"]

    try:
        product = Product.objects.get(id=product_id, available=True)
    except Product.DoesNotExist as exc:
        raise NotFound("Product not found.") from exc

    cart.add(product=product, quantity=quantity, override_quantity=override)
    return Response({"message": "Product added to cart"}, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def cart_remove(request, product_id):
    """从购物车移除商品"""
    cart = Cart(request)

    try:
        product = Product.objects.get(id=product_id)
    except Product.DoesNotExist as exc:
        raise NotFound("Product not found.") from exc

    cart.remove(product)
    return Response({"message": "Product removed from cart"}, status=status.HTTP_200_OK)


@api_view(["POST"])
@permission_classes([AllowAny])
def cart_clear(request):
    """清空购物车"""
    cart = Cart(request)
    cart.clear()
    return Response({"message": "Cart cleared"}, status=status.HTTP_200_OK)
