from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .cart import Cart
from .serializers import (
    CartAddProductSerializer,
    CartRemoveProductSerializer,
    CartSerializer,
)


@api_view(["GET"])
@permission_classes([AllowAny])
def cart_detail(request):
    """获取购物车详情"""
    cart = Cart(request)
    items = []

    for item in cart:
        items.append(
            {
                "product_id": item["product"].id,
                "name": item["product"].name,
                "price": float(item["price"]),
                "quantity": item["quantity"],
                "total_price": float(item["total_price"]),
            }
        )

    data = {"items": items, "total_price": float(cart.get_total_price())}

    serializer = CartSerializer(data)
    return Response(serializer.data)


@api_view(["POST"])
@permission_classes([AllowAny])
def cart_add(request):
    """添加商品到购物车"""
    cart = Cart(request)
    serializer = CartAddProductSerializer(data=request.data)

    if serializer.is_valid():
        product_id = serializer.validated_data["product_id"]
        quantity = serializer.validated_data["quantity"]
        override = serializer.validated_data["override"]

        try:
            from shop.models import Product

            product = Product.objects.get(id=product_id, available=True)
            cart.add(product, quantity, override)
            return Response(
                {"message": "Product added to cart"}, status=status.HTTP_200_OK
            )
        except Product.DoesNotExist:
            return Response(
                {"error": "Product not found"}, status=status.HTTP_404_NOT_FOUND
            )

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
@permission_classes([AllowAny])
def cart_remove(request):
    """从购物车移除商品"""
    cart = Cart(request)
    serializer = CartRemoveProductSerializer(data=request.data)

    if serializer.is_valid():
        product_id = serializer.validated_data["product_id"]
        cart.remove(product_id)
        return Response(
            {"message": "Product removed from cart"}, status=status.HTTP_200_OK
        )

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
@permission_classes([AllowAny])
def cart_clear(request):
    """清空购物车"""
    cart = Cart(request)
    cart.clear()
    return Response({"message": "Cart cleared"}, status=status.HTTP_200_OK)
