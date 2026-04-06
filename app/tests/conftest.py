from unittest.mock import patch

import pytest
from django.test import Client


@pytest.fixture
def client():
    return Client()


@pytest.fixture
def no_sleep():
    """Patch time.sleep in views — yields the mock so callers can assert on it."""
    with patch("demo.views.time.sleep") as mock_sleep:
        yield mock_sleep


@pytest.fixture
def force_pass():
    """Force random.random() → 0.5, above both thresholds (0.05 orders, 0.1 products)."""
    with patch("demo.views.random.random", return_value=0.5):
        yield


@pytest.fixture
def force_reject():
    """Force random.random() → 0.01, below both thresholds."""
    with patch("demo.views.random.random", return_value=0.01):
        yield
