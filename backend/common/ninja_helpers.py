import json
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from django.core.paginator import Paginator


def parse_json_body(request):
    if not request.body:
        return {}
    try:
        return json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def parse_decimal(value, default=None):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return default


def paginate_queryset(request, queryset, serializer, page_size=20):
    page_raw = request.GET.get("page", "1")
    try:
        page_number = int(page_raw)
    except (TypeError, ValueError):
        page_number = 1
    if page_number <= 0:
        page_number = 1

    paginator = Paginator(queryset, page_size)
    page_obj = paginator.get_page(page_number)

    base_path = request.path

    def _build_page_url(target_page):
        query = request.GET.copy()
        query["page"] = str(target_page)
        return f"{base_path}?{urlencode(query, doseq=True)}"

    return {
        "count": paginator.count,
        "next": (
            _build_page_url(page_obj.next_page_number())
            if page_obj.has_next()
            else None
        ),
        "previous": (
            _build_page_url(page_obj.previous_page_number())
            if page_obj.has_previous()
            else None
        ),
        "results": [serializer(item, request) for item in page_obj.object_list],
    }
