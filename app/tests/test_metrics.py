"""
Tests for the /metrics endpoint provided by django-prometheus.

These verify the full instrumentation pipeline — that hitting API endpoints
causes the expected Prometheus counters to appear in the /metrics output.
"""

import json
from unittest.mock import patch

import pytest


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
        for line in metrics.splitlines():
            if (
                "django_http_requests_total_by_method_total" in line
                and 'method="GET"' in line
                and not line.startswith("#")
            ):
                assert float(line.split()[-1]) > 0
                return
        pytest.fail("GET request counter not found in /metrics output")

    def test_orders_custom_metric_present(self, client):
        assert b"orders_created_total" in client.get("/metrics").content

    def test_orders_created_label_after_successful_order(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            client.post(
                "/api/orders/",
                data=json.dumps({"item": "x"}),
                content_type="application/json",
            )
        metrics = client.get("/metrics").content.decode()
        assert 'orders_created_total{status="created"}' in metrics

    def test_orders_rejected_label_after_random_rejection(self, client):
        with patch("demo.views.random.random", return_value=0.01):
            client.post(
                "/api/orders/",
                data=json.dumps({"item": "x"}),
                content_type="application/json",
            )
        metrics = client.get("/metrics").content.decode()
        assert 'orders_created_total{status="rejected"}' in metrics

    def test_orders_rejected_label_after_invalid_json(self, client):
        with patch("demo.views.random.random", return_value=0.5):
            client.post(
                "/api/orders/",
                data="bad-json{",
                content_type="application/json",
            )
        metrics = client.get("/metrics").content.decode()
        assert 'orders_created_total{status="rejected"}' in metrics
