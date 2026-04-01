from django.urls import resolve


class TestURLRouting:
    def test_health_resolves(self):
        assert resolve("/api/health/").func.__name__ == "health"

    def test_users_resolves(self):
        assert resolve("/api/users/").func.__name__ == "users"

    def test_orders_resolves(self):
        assert resolve("/api/orders/").func.__name__ == "orders"

    def test_product_detail_resolves(self):
        match = resolve("/api/products/1/")
        assert match.func.__name__ == "product_detail"
        assert match.kwargs["product_id"] == 1

    def test_slow_resolves(self):
        assert resolve("/api/slow/").func.__name__ == "slow"

    def test_metrics_resolves(self):
        match = resolve("/metrics")
        assert match is not None
