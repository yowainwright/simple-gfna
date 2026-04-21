"""
Tests for the /metrics endpoint provided by django-prometheus.

These verify the full instrumentation pipeline — that hitting API endpoints
causes the expected Prometheus counters to appear in the /metrics output.
"""

import json


class TestMetricsEndpoint:
    def test_returns_200(self, client):
        assert client.get("/metrics").status_code == 200

    def test_content_type_is_plain_text(self, client):
        assert "text/plain" in client.get("/metrics").headers["Content-Type"]

    def test_contains_django_http_requests_metric(self, client):
        assert b"django_http_requests_total_by_method_total" in client.get("/metrics").content

    def test_request_increments_counter(self, client):
        client.get("/api/health/")
        metrics = client.get("/metrics").content.decode()
        counter_lines = [
            line
            for line in metrics.splitlines()
            if "django_http_requests_total_by_method_total" in line
            and 'method="GET"' in line
            and not line.startswith("#")
        ]
        assert counter_lines, "GET counter not found in /metrics — matching lines: " + str(
            [ln for ln in metrics.splitlines() if "django_http_requests" in ln]
        )
        assert float(counter_lines[0].split()[-1]) > 0, f"Counter is zero: {counter_lines[0]}"

    def test_orders_custom_metric_present(self, client):
        assert b"orders_created_total" in client.get("/metrics").content

    def test_orders_created_label_after_successful_order(self, client, force_pass):
        client.post(
            "/api/orders/",
            data=json.dumps({"item": "x"}),
            content_type="application/json",
        )
        assert 'orders_created_total{status="created"}' in client.get("/metrics").content.decode()

    def test_orders_rejected_label_after_random_rejection(self, client, force_reject):
        client.post(
            "/api/orders/",
            data=json.dumps({"item": "x"}),
            content_type="application/json",
        )
        assert 'orders_created_total{status="rejected"}' in client.get("/metrics").content.decode()

    def test_orders_rejected_label_after_invalid_json(self, client, force_pass):
        client.post(
            "/api/orders/",
            data="bad-json{",
            content_type="application/json",
        )
        assert 'orders_created_total{status="rejected"}' in client.get("/metrics").content.decode()
