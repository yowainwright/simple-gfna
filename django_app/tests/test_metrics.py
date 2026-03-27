"""
Tests for the /metrics endpoint provided by django-prometheus.

These verify the full instrumentation pipeline — that hitting API endpoints
causes the expected Prometheus counters to appear in the /metrics output.
"""

import pytest


@pytest.mark.django_db
class TestMetricsEndpoint:
    def test_returns_200(self, client):
        response = client.get("/metrics")
        assert response.status_code == 200

    def test_content_type_is_plain_text(self, client):
        response = client.get("/metrics")
        assert "text/plain" in response.headers["Content-Type"]

    def test_contains_django_http_requests_metric(self, client):
        response = client.get("/metrics")
        assert b"django_http_requests_total_by_method_total" in response.content

    def test_request_increments_counter(self, client):
        # Trigger a request so the counter is non-zero
        client.get("/api/health/")

        metrics = client.get("/metrics").content.decode()

        # Find the GET counter line and assert it is > 0
        for line in metrics.splitlines():
            if "django_http_requests_total_by_method_total" in line and 'method="GET"' in line and not line.startswith("#"):
                value = float(line.split()[-1])
                assert value > 0
                return

        pytest.fail("GET request counter not found in /metrics output")

    def test_orders_custom_metric_present(self, client):
        """Custom business counter should be visible in /metrics."""
        response = client.get("/metrics")
        assert b"orders_created_total" in response.content
