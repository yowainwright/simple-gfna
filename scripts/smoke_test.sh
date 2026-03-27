#!/usr/bin/env bash
# End-to-end smoke test — spins up the full stack, verifies each service,
# then tears it down. Useful in CI or before deploying.
#
# Requirements: docker, docker compose, curl, jq

set -euo pipefail

GRAFANA_PASS="${GRAFANA_ADMIN_PASSWORD:-admin}"
PASS=0
FAIL=0

ok()   { echo "  [PASS] $1"; PASS=$((PASS + 1)); }
fail() { echo "  [FAIL] $1"; FAIL=$((FAIL + 1)); }

wait_for() {
    local url="$1" label="$2" retries=30
    echo "  Waiting for $label..."
    for ((i = 1; i <= retries; i++)); do
        if curl -sf "$url" -o /dev/null 2>/dev/null; then
            ok "$label is up"
            return 0
        fi
        sleep 2
    done
    fail "$label did not respond after $((retries * 2))s"
    return 1
}

echo "==> Starting stack"
docker compose up -d --wait

echo
echo "==> Checking services"

wait_for "http://localhost:8000/api/health/" "Django"
wait_for "http://localhost:9090/-/ready"     "Prometheus"
wait_for "http://localhost:3000/api/health"  "Grafana"

echo
echo "==> Verifying Django /metrics"
if curl -sf http://localhost:8000/metrics | grep -q "django_http_requests_total_by_method_total"; then
    ok "/metrics contains django_http_requests_total_by_method_total"
else
    fail "/metrics missing expected metric"
fi

echo
echo "==> Verifying Prometheus target"
TARGET_STATE=$(curl -sf "http://localhost:9090/api/v1/targets" | jq -r '.data.activeTargets[0].health')
if [[ "$TARGET_STATE" == "up" ]]; then
    ok "Prometheus target is 'up'"
else
    fail "Prometheus target state: $TARGET_STATE (expected 'up')"
fi

echo
echo "==> Verifying Grafana provisioned dashboard"
DASH_COUNT=$(curl -sf -u "admin:${GRAFANA_PASS}" "http://localhost:3000/api/search?type=dash-db" | jq '. | length')
if [[ "$DASH_COUNT" -ge 1 ]]; then
    ok "Grafana has $DASH_COUNT provisioned dashboard(s)"
else
    fail "No dashboards found in Grafana"
fi

echo
echo "==> Tearing down stack"
docker compose down -v

echo
echo "=============================="
echo "Results: ${PASS} passed, ${FAIL} failed"
echo "=============================="

[[ "$FAIL" -eq 0 ]]
