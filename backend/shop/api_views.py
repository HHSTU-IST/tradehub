from django.db.models import Avg, Count, Q
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Category, Product, ProductComment
from .serializers import (
    CategorySerializer,
    ProductCommentCreateSerializer,
    ProductCommentSerializer,
    ProductSerializer,
)


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.annotate(
        product_count=Count("products", filter=Q(products__available=True))
    ).order_by("name")
    serializer_class = CategorySerializer


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = (
        Product.objects.filter(available=True)
        .select_related("category")
        .annotate(
            comment_count=Count("comments", filter=Q(comments__is_public=True)),
            average_rating=Avg("comments__rating", filter=Q(comments__is_public=True)),
        )
        .order_by("name")
    )
    serializer_class = ProductSerializer
    filter_backends = (filters.SearchFilter, filters.OrderingFilter)
    search_fields = ("name", "description", "category__name")
    ordering_fields = ("price", "created", "name")
    ordering = ("name",)

    def get_queryset(self):
        queryset = super().get_queryset()
        category_slug = self.request.query_params.get("category")
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)
        return queryset

    @action(detail=False, methods=["get"])
    def by_category(self, request):
        category_slug = request.query_params.get("category")
        if category_slug:
            products = self.get_queryset().filter(category__slug=category_slug)
        else:
            products = self.get_queryset()

        page = self.paginate_queryset(products)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(products, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"], url_path="new-arrivals")
    def new_arrivals(self, request):
        limit_param = request.query_params.get("limit", "8")
        try:
            limit = int(limit_param)
        except ValueError:
            return Response(
                {"detail": "Query parameter 'limit' must be an integer."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if limit <= 0 or limit > 50:
            return Response(
                {"detail": "Query parameter 'limit' must be between 1 and 50."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.get_queryset().order_by("-created", "-id")[:limit]
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"])
    def search(self, request):
        keyword = request.query_params.get("q", "").strip()
        if not keyword:
            return Response(
                {"detail": "Query parameter 'q' is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.get_queryset().filter(
            Q(name__icontains=keyword)
            | Q(description__icontains=keyword)
            | Q(category__name__icontains=keyword)
        )

        ordering = request.query_params.get("ordering")
        if ordering and ordering.lstrip("-") in self.ordering_fields:
            queryset = queryset.order_by(ordering)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get", "post"])
    def comments(self, request, pk=None):
        product = self.get_object()

        if request.method == "GET":
            comments = ProductComment.objects.filter(product=product, is_public=True)
            page = self.paginate_queryset(comments)
            if page is not None:
                serializer = ProductCommentSerializer(page, many=True)
                return self.get_paginated_response(serializer.data)

            serializer = ProductCommentSerializer(comments, many=True)
            return Response(serializer.data)

        serializer = ProductCommentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = ProductComment.objects.create(
            product=product, **serializer.validated_data
        )
        result = ProductCommentSerializer(comment)
        return Response(result.data, status=status.HTTP_201_CREATED)
