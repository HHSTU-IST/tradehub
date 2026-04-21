from cart.cart import Cart
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .models import Order, OrderItem
from .serializers import OrderCreateSerializer, OrderDetailSerializer


@api_view(["POST"])
@permission_classes([AllowAny])
def order_create(request):
    cart = Cart(request)
    if len(cart) == 0:
        return Response(
            {"detail": "Cart is empty."}, status=status.HTTP_400_BAD_REQUEST
        )

    serializer = OrderCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    order = serializer.save()

    order_items = []
    for item in cart:
        order_items.append(
            OrderItem(
                order=order,
                product=item["product"],
                price=item["price"],
                quantity=item["quantity"],
            )
        )
    OrderItem.objects.bulk_create(order_items)
    cart.clear()

    result = OrderDetailSerializer(order, context={"request": request})
    return Response(result.data, status=status.HTTP_201_CREATED)


@api_view(["GET"])
@permission_classes([AllowAny])
def order_list(request):
    queryset = Order.objects.prefetch_related("items__product").all()
    email = request.query_params.get("email")
    if email:
        queryset = queryset.filter(email__iexact=email)

    serializer = OrderDetailSerializer(
        queryset, many=True, context={"request": request}
    )
    return Response(serializer.data)


@api_view(["GET"])
@permission_classes([AllowAny])
def order_detail(request, order_id):
    order = get_object_or_404(
        Order.objects.prefetch_related("items__product"), id=order_id
    )
    serializer = OrderDetailSerializer(order, context={"request": request})
    return Response(serializer.data)
