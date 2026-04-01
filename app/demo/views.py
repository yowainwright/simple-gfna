import json
import random
import time

from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from prometheus_client import Counter

# Custom business metric — demonstrates manual instrumentation alongside
# the automatic metrics provided by django-prometheus.
orders_created = Counter(
    "orders_created_total",
    "Total orders created, by outcome",
    ["status"],
)

_MOCK_USERS = [
    {"id": 1, "name": "Alice"},
    {"id": 2, "name": "Bob"},
    {"id": 3, "name": "Carol"},
]

_MOCK_PRODUCTS = {
    1: {"id": 1, "name": "Widget", "price": 9.99},
    2: {"id": 2, "name": "Gadget", "price": 49.99},
    3: {"id": 3, "name": "Doohickey", "price": 4.99},
}


@require_GET
def health(request):
    """Baseline — always fast, always 200. Good to pin in dashboards."""
    return JsonResponse({"status": "ok"})


@require_GET
def users(request):
    """Simulates a normal read endpoint with slight variable latency."""
    time.sleep(random.uniform(0.01, 0.1))
    return JsonResponse({"users": _MOCK_USERS})


@require_POST
def orders(request):
    """
    Simulates a write endpoint. ~5 % of requests are rejected (bad input)
    so the error-rate panel shows a non-zero baseline.
    """
    if random.random() < 0.05:
        orders_created.labels(status="rejected").inc()
        return JsonResponse({"error": "invalid payload"}, status=400)

    try:
        body = json.loads(request.body or "{}")
    except json.JSONDecodeError:
        orders_created.labels(status="rejected").inc()
        return JsonResponse({"error": "invalid JSON"}, status=400)

    orders_created.labels(status="created").inc()
    return JsonResponse(
        {"order": {"item": body.get("item", "unknown"), "id": random.randint(1000, 9999)}},
        status=201,
    )


@require_GET
def product_detail(request, product_id):
    """~10 % 404 rate so the dashboard shows missing-resource noise."""
    if random.random() < 0.1 or product_id not in _MOCK_PRODUCTS:
        return JsonResponse({"error": "not found"}, status=404)
    return JsonResponse(_MOCK_PRODUCTS[product_id])


@require_GET
def slow(request):
    """Always slow — exists purely to create a visible latency spike in dashboards."""
    time.sleep(random.uniform(0.5, 2.0))
    return JsonResponse({"message": "slow response"})
