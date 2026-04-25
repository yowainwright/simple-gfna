"""
E2E test fixtures. Run via: mise run e2e

Secrets are injected by `op run --env-file=.env.example` in the mise task —
do not hardcode credentials here.
"""

import os

import httpx
import pytest

DJANGO_URL = os.getenv("DJANGO_URL", "http://localhost:8000")
PROMETHEUS_URL = os.getenv("PROMETHEUS_URL", "http://localhost:9090")
GRAFANA_URL = os.getenv("GRAFANA_URL", "http://localhost:3000")
GRAFANA_USER = os.environ.get("GRAFANA_ADMIN_USER", "admin")


def _is_up(url: str) -> bool:
    try:
        httpx.get(url, timeout=2.0)
        return True
    except Exception:
        return False


@pytest.fixture(scope="session")
def django_url():
    if not _is_up(f"{DJANGO_URL}/api/health/"):
        pytest.skip("Django not reachable — run: mise run up")
    return DJANGO_URL


@pytest.fixture(scope="session")
def prometheus_url(django_url):
    if not _is_up(f"{PROMETHEUS_URL}/-/ready"):
        pytest.skip("Prometheus not reachable")
    return PROMETHEUS_URL


@pytest.fixture(scope="session")
def grafana_url(django_url):
    if not _is_up(f"{GRAFANA_URL}/api/health"):
        pytest.skip("Grafana not reachable")
    return GRAFANA_URL


@pytest.fixture(scope="session")
def grafana_auth(grafana_url):
    grafana_password = os.environ.get("GRAFANA_ADMIN_PASSWORD")
    if grafana_password is None:
        pytest.fail(
            "GRAFANA_ADMIN_PASSWORD is not set. "
            "Run e2e tests via: mise run e2e (which injects secrets via op run)"
        )
    return (GRAFANA_USER, grafana_password)
