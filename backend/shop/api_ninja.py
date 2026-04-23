from typing import Any

from common.ninja_helpers import paginate_queryset, parse_decimal, parse_json_body
from django.db.models import (
    Avg,
    Count,
    Exists,
    F,
    IntegerField,
    OuterRef,
    Q,
    Subquery,
    Sum,
    Value,
)
from django.db.models.functions import Coalesce
from django.utils import timezone
from ninja import Router
from orders.models import Coupon, OrderItem

from .models import Category, Product, ProductComment

router = Router(tags=["shop"])
API_RESPONSES = {200: Any, 201: Any, 400: Any, 401: Any, 403: Any, 404: Any}

ORDERING_FIELDS = {"price", "created", "sold_count"}
PAID_ORDER_STATUSES = frozenset(("paid", "processing", "shipped", "delivered"))
BOOLEAN_TRUE_VALUES = frozenset(("1", "true", "yes", "y", "on"))
BOOLEAN_FALSE_VALUES = frozenset(("0", "false", "no", "n", "off"))


def _category_to_dict(category, _request):
    return {
        "id": category.id,
        "name": category.name,
        "slug": category.slug,
        "product_count": int(getattr(category, "product_count", 0)),
    }


def _product_to_dict(product, request):
    image_url = request.build_absolute_uri(product.image.url) if product.image else None
    average_rating = getattr(product, "average_rating", None)
    return {
        "id": product.id,
        "name": product.name,
        "slug": product.slug,
        "category": product.category_id,
        "category_name": product.category.name,
        "image": image_url,
        "image_url": image_url,
        "description": product.description,
        "price": str(product.price),
        "comment_count": int(getattr(product, "comment_count", 0)),
        "sold_count": int(getattr(product, "sold_count", 0)),
        "average_rating": (
            None if average_rating is None else round(float(average_rating), 2)
        ),
        "available": product.available,
        "created": product.created,
        "updated": product.updated,
    }


def _comment_to_dict(comment, _request):
    return {
        "id": comment.id,
        "product_id": comment.product_id,
        "author_name": comment.author_name,
        "rating": comment.rating,
        "content": comment.content,
        "created": comment.created,
    }


def _product_queryset():
    sold_count_subquery = (
        OrderItem.objects.filter(
            product_id=OuterRef("pk"),
            order__status__in=PAID_ORDER_STATUSES,
        )
        .values("product_id")
        .annotate(total=Sum("quantity"))
        .values("total")[:1]
    )

    return (
        Product.objects.filter(available=True)
        .select_related("category")
        .annotate(
            comment_count=Count("comments", filter=Q(comments__is_public=True)),
            average_rating=Avg("comments__rating", filter=Q(comments__is_public=True)),
            sold_count=Coalesce(
                Subquery(sold_count_subquery, output_field=IntegerField()),
                Value(0),
                output_field=IntegerField(),
            ),
        )
        .order_by("-created", "-id")
    )


def _apply_product_ordering(request, queryset):
    ordering = request.GET.get("ordering")
    if ordering and ordering.lstrip("-") in ORDERING_FIELDS:
        secondary_ordering = "-id" if ordering.startswith("-") else "id"
        return queryset.order_by(ordering, secondary_ordering)
    return queryset


def _apply_product_filters(request, queryset):
    category_slug = request.GET.get("category")
    if category_slug:
        queryset = queryset.filter(category__slug=category_slug)

    search = request.GET.get("search", "").strip()
    if search:
        queryset = queryset.filter(
            Q(name__icontains=search)
            | Q(description__icontains=search)
            | Q(category__name__icontains=search)
        )

    min_price_raw = request.GET.get("min_price")
    if min_price_raw not in (None, ""):
        min_price = parse_decimal(min_price_raw)
        if min_price is None:
            return None, {
                "detail": "Query parameter 'min_price' must be a valid decimal."
            }
        if min_price < 0:
            return None, {"detail": "Query parameter 'min_price' must be >= 0."}
        queryset = queryset.filter(price__gte=min_price)

    max_price_raw = request.GET.get("max_price")
    if max_price_raw not in (None, ""):
        max_price = parse_decimal(max_price_raw)
        if max_price is None:
            return None, {
                "detail": "Query parameter 'max_price' must be a valid decimal."
            }
        if max_price < 0:
            return None, {"detail": "Query parameter 'max_price' must be >= 0."}
        queryset = queryset.filter(price__lte=max_price)

    if min_price_raw not in (None, "") and max_price_raw not in (None, ""):
        min_price = parse_decimal(min_price_raw)
        max_price = parse_decimal(max_price_raw)
        if min_price is not None and max_price is not None and min_price > max_price:
            return None, {
                "detail": "Query parameter 'min_price' must be <= 'max_price'."
            }

    coupon_eligible_raw = request.GET.get("coupon_eligible")
    if coupon_eligible_raw not in (None, ""):
        coupon_eligible_value = str(coupon_eligible_raw).strip().lower()
        if coupon_eligible_value in BOOLEAN_TRUE_VALUES:
            coupon_eligible = True
        elif coupon_eligible_value in BOOLEAN_FALSE_VALUES:
            coupon_eligible = False
        else:
            return None, {
                "detail": (
                    "Query parameter 'coupon_eligible' must be a boolean "
                    "(true/false)."
                )
            }

        now = timezone.now()
        valid_coupons = Coupon.objects.filter(active=True).filter(
            Q(valid_from__isnull=True) | Q(valid_from__lte=now),
            Q(valid_to__isnull=True) | Q(valid_to__gte=now),
        )
        valid_coupons = valid_coupons.filter(
            Q(usage_limit__isnull=True) | Q(used_count__lt=F("usage_limit"))
        )
        eligible_coupon_subquery = valid_coupons.filter(
            min_order_amount__lte=OuterRef("price")
        )
        if coupon_eligible:
            queryset = queryset.filter(Exists(eligible_coupon_subquery))
        else:
            queryset = queryset.exclude(Exists(eligible_coupon_subquery))

    return _apply_product_ordering(request, queryset), None


@router.get("/categories/", response=API_RESPONSES)
def categories_list(request):
    queryset = Category.objects.annotate(
        product_count=Count("products", filter=Q(products__available=True))
    ).order_by("name")
    return paginate_queryset(request, queryset, _category_to_dict)


@router.get("/products/", response=API_RESPONSES)
def products_list(request):
    queryset, error = _apply_product_filters(request, _product_queryset())
    if error is not None:
        return 400, error
    return paginate_queryset(request, queryset, _product_to_dict)


@router.get("/products/by_category/", response=API_RESPONSES)
def products_by_category(request):
    queryset, error = _apply_product_filters(request, _product_queryset())
    if error is not None:
        return 400, error
    return paginate_queryset(request, queryset, _product_to_dict)


@router.get("/products/new-arrivals/", response=API_RESPONSES)
def products_new_arrivals(request):
    limit_param = request.GET.get("limit", "8")
    try:
        limit = int(limit_param)
    except (TypeError, ValueError):
        return 400, {"detail": "Query parameter 'limit' must be an integer."}

    if limit <= 0 or limit > 50:
        return 400, {"detail": "Query parameter 'limit' must be between 1 and 50."}

    queryset = _product_queryset().order_by("-created", "-id")[:limit]
    return [_product_to_dict(product, request) for product in queryset]


@router.get("/products/search/", response=API_RESPONSES)
def products_search(request):
    keyword = request.GET.get("q", "").strip()
    if not keyword:
        return 400, {"detail": "Query parameter 'q' is required."}

    queryset = _product_queryset().filter(
        Q(name__icontains=keyword)
        | Q(description__icontains=keyword)
        | Q(category__name__icontains=keyword)
    )
    queryset, error = _apply_product_filters(request, queryset)
    if error is not None:
        return 400, error
    return paginate_queryset(request, queryset, _product_to_dict)


@router.get("/products/{product_id}/comments/", response=API_RESPONSES)
def product_comments_list(request, product_id: int):
    try:
        product = Product.objects.get(id=product_id, available=True)
    except Product.DoesNotExist:
        return 404, {"detail": "Not found."}

    comments = ProductComment.objects.filter(product=product, is_public=True)
    return paginate_queryset(request, comments, _comment_to_dict)


@router.post("/products/{product_id}/comments/", response=API_RESPONSES)
def product_comments_create(request, product_id: int):
    try:
        product = Product.objects.get(id=product_id, available=True)
    except Product.DoesNotExist:
        return 404, {"detail": "Not found."}

    payload = parse_json_body(request)
    if payload is None:
        return 400, {"detail": "Invalid JSON body."}

    errors = {}
    author_name = str(payload.get("author_name", "")).strip()
    content = str(payload.get("content", "")).strip()
    rating_raw = payload.get("rating")

    if not author_name:
        errors["author_name"] = ["This field is required."]
    elif len(author_name) > 100:
        errors["author_name"] = ["Ensure this field has no more than 100 characters."]

    try:
        rating = int(rating_raw)
    except (TypeError, ValueError):
        rating = None
        errors["rating"] = ["A valid integer is required."]
    else:
        if rating < 1 or rating > 5:
            errors["rating"] = ["Ensure this value is less than or equal to 5."]

    if not content:
        errors["content"] = ["This field is required."]
    elif len(content) > 2000:
        errors["content"] = ["Ensure this field has no more than 2000 characters."]

    if errors:
        return 400, errors

    comment = ProductComment.objects.create(
        product=product, author_name=author_name, rating=rating, content=content
    )
    return 201, _comment_to_dict(comment, request)


@router.get("/products/{product_id}/", response=API_RESPONSES)
def product_detail(request, product_id: int):
    try:
        product = _product_queryset().get(id=product_id)
    except Product.DoesNotExist:
        return 404, {"detail": "Not found."}
    return _product_to_dict(product, request)
