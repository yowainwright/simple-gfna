#!/usr/bin/env python3
"""
Traffic generator using RxPY observable streams.

Each endpoint gets its own interval-based observable emitting at a realistic
rate. rx.merge combines them into a single mixed-traffic stream, giving the
Grafana dashboards varied data immediately after `mise run up`.

Usage:
    mise run traffic
    BASE_URL=http://yourdomain.com mise run traffic
"""
import os
import random
import sys
import time

import httpx
import reactivex as rx
from reactivex import operators as ops
from reactivex.scheduler import ThreadPoolScheduler

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8000")

_client = httpx.Client(timeout=15)
_scheduler = ThreadPoolScheduler(4)


def _get(path: str) -> None:
    try:
        _client.get(f"{BASE_URL}{path}")
    except Exception:
        pass


def _post(path: str, **kwargs) -> None:
    try:
        _client.post(f"{BASE_URL}{path}", **kwargs)
    except Exception:
        pass


# Each stream emits a callable; the subscriber executes it.
# Rates are chosen to produce interesting but not overwhelming traffic.
streams = [
    # Health — fast baseline, high frequency
    rx.interval(1.0, scheduler=_scheduler).pipe(
        ops.map(lambda _: lambda: _get("/api/health/"))
    ),
    # Users — normal read
    rx.interval(2.0, scheduler=_scheduler).pipe(
        ops.map(lambda _: lambda: _get("/api/users/"))
    ),
    # Products — mix of 200s and 404s (ids 1-3 exist, 4-5 do not)
    rx.interval(1.5, scheduler=_scheduler).pipe(
        ops.map(lambda _: lambda: _get(f"/api/products/{random.randint(1, 5)}/"))
    ),
    # Orders — write endpoint, ~5 % server-side rejection rate
    rx.interval(3.0, scheduler=_scheduler).pipe(
        ops.map(lambda _: lambda: _post("/api/orders/", json={"item": "widget"}))
    ),
    # Slow — infrequent; creates a clear latency spike in the p95/p99 panel
    rx.interval(8.0, scheduler=_scheduler).pipe(
        ops.map(lambda _: lambda: _get("/api/slow/"))
    ),
]

print(f"Generating traffic → {BASE_URL}  (Ctrl+C to stop)", flush=True)

subscription = rx.merge(*streams).subscribe(on_next=lambda action: action())

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    subscription.dispose()
    _client.close()
    sys.exit(0)
