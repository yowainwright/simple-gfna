"""
End-to-end tests for the full simple-grafana stack.

Requires a running stack: mise run up

These tests verify the complete observability pipeline:
  Django API → Prometheus scrape → Grafana dashboards
"""

import time

import httpx
import pytest


class TestDjangoAPI:
    def test_health(self, django_url):
        r = httpx.get(f"{django_url}/api/health/")
        assert r.status_code == 200
        assert r.json() == {"status": "ok"}

    def test_users(self, django_url):
        r = httpx.get(f"{django_url}/api/users/")
        assert r.status_code == 200
        data = r.json()
        assert "users" in data
        assert len(data["users"]) > 0

    def test_orders_accepted_or_rejected(self, django_url):
        r = httpx.post(f"{django_url}/api/orders/", json={"item": "e2e-widget"})
        assert r.status_code in (201, 400)

    def test_orders_eventually_succeeds(self, django_url):
        # 5% rejection rate: P(all 50 requests reject) = 0.05^50, effectively zero.
        for _ in range(50):
            r = httpx.post(f"{django_url}/api/orders/", json={"item": "e2e-widget"})
            if r.status_code == 201:
                assert r.json()["order"]["item"] == "e2e-widget"
                return
        pytest.fail("All 50 order attempts rejected — is the rejection rate above 5%?")

    def test_product_known_id(self, django_url):
        r = httpx.get(f"{django_url}/api/products/1/")
        assert r.status_code in (200, 404)

    def test_product_unknown_id(self, django_url):
        r = httpx.get(f"{django_url}/api/products/9999/")
        assert r.status_code == 404

    def test_slow_endpoint(self, django_url):
        r = httpx.get(f"{django_url}/api/slow/", timeout=10.0)
        assert r.status_code == 200
        assert "message" in r.json()

    def test_metrics_endpoint(self, django_url):
        r = httpx.get(f"{django_url}/metrics")
        assert r.status_code == 200
        assert "django_http_requests_total_by_method_total" in r.text

    def test_metrics_reflect_traffic(self, django_url):
        for _ in range(3):
            httpx.get(f"{django_url}/api/health/")
        metrics = httpx.get(f"{django_url}/metrics").text
        for line in metrics.splitlines():
            if (
                "django_http_requests_total_by_method_total" in line
                and 'method="GET"' in line
                and not line.startswith("#")
            ):
                assert float(line.split()[-1]) > 0
                return
        pytest.fail("GET counter not found in /metrics after hitting health endpoint")

    def test_orders_counter_in_metrics(self, django_url):
        httpx.post(f"{django_url}/api/orders/", json={"item": "probe"})
        assert "orders_created_total" in httpx.get(f"{django_url}/metrics").text


class TestPrometheus:
    def test_ready(self, prometheus_url):
        assert httpx.get(f"{prometheus_url}/-/ready").status_code == 200

    def test_has_active_targets(self, prometheus_url):
        r = httpx.get(f"{prometheus_url}/api/v1/targets")
        assert r.status_code == 200
        assert len(r.json()["data"]["activeTargets"]) > 0

    def test_django_target_is_up(self, prometheus_url):
        targets = httpx.get(f"{prometheus_url}/api/v1/targets").json()["data"]["activeTargets"]
        django_targets = [t for t in targets if "8000" in t.get("scrapeUrl", "")]
        assert django_targets, "No Django target found in Prometheus"
        assert django_targets[0]["health"] == "up"

    def test_django_metrics_queryable(self, prometheus_url, django_url):
        # Seed some traffic then wait for a scrape cycle
        for _ in range(5):
            httpx.get(f"{django_url}/api/health/")
        time.sleep(16)  # Prometheus scrapes every 15 s

        r = httpx.get(
            f"{prometheus_url}/api/v1/query",
            params={"query": "django_http_requests_total_by_method_total"},
        )
        assert r.status_code == 200
        assert len(r.json()["data"]["result"]) > 0


class TestGrafana:
    def test_health(self, grafana_url):
        r = httpx.get(f"{grafana_url}/api/health")
        assert r.status_code == 200
        assert r.json()["database"] == "ok"

    def test_prometheus_datasource_provisioned(self, grafana_url, grafana_auth):
        r = httpx.get(f"{grafana_url}/api/datasources", auth=grafana_auth)
        assert r.status_code == 200
        types = [ds["type"] for ds in r.json()]
        assert "prometheus" in types

    def test_dashboards_provisioned(self, grafana_url, grafana_auth):
        r = httpx.get(f"{grafana_url}/api/search?type=dash-db", auth=grafana_auth)
        assert r.status_code == 200
        assert len(r.json()) >= 1

    def test_datasource_reachable_from_grafana(self, grafana_url, grafana_auth):
        r = httpx.get(f"{grafana_url}/api/datasources", auth=grafana_auth)
        datasources = r.json()
        prom_ds = next((ds for ds in datasources if ds["type"] == "prometheus"), None)
        assert prom_ds is not None

        health_url = f"{grafana_url}/api/datasources/{prom_ds['id']}/health"
        r = httpx.get(health_url, auth=grafana_auth)
        assert r.status_code == 200
