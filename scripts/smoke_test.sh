#!/usr/bin/env bash
# End-to-end smoke test — spins up the full stack, verifies each service,
# then tears it down. Useful in CI or before deploying.
#
# Requirements: docker, docker compose, curl, jq

set -euo pipefail

ROOT="$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
COMPOSE_FILE="$ROOT/opts/docker/compose.yml"
ENV_FILE="$ROOT/.env"
PASS=0
FAIL=0
TEARDOWN_COMPLETE=0
COMPOSE=(docker compose -f "$COMPOSE_FILE")

if [[ -f "$ENV_FILE" ]]; then
    COMPOSE=(docker compose --env-file "$ENV_FILE" -f "$COMPOSE_FILE")
fi

ok()   { echo "  [PASS] $1"; PASS=$((PASS + 1)); }
fail() { echo "  [FAIL] $1"; FAIL=$((FAIL + 1)); }

read_env_value() {
    local key="$1"
    [[ -f "$ENV_FILE" ]] || return 1
    awk -F= -v key="$key" '$1 == key { print substr($0, index($0, "=") + 1); exit }' "$ENV_FILE"
}

GRAFANA_PASS="${GRAFANA_ADMIN_PASSWORD:-}"
if [[ -z "$GRAFANA_PASS" && -f "$ENV_FILE" ]]; then
    GRAFANA_PASS="$(read_env_value GRAFANA_ADMIN_PASSWORD 2>/dev/null || true)"
fi

if [[ -z "$GRAFANA_PASS" ]]; then
    echo "Error: GRAFANA_ADMIN_PASSWORD is not set." >&2
    echo "Run via: mise run smoke or set it in your shell/.env." >&2
    exit 1
fi

cleanup() {
    if [[ "$TEARDOWN_COMPLETE" -eq 0 ]]; then
        echo
        echo "==> Tearing down stack"
        "${COMPOSE[@]}" down -v >/dev/null 2>&1 || true
    fi
}
trap cleanup EXIT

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

wait_for_check() {
    local label="$1" retries="${2:-30}"; shift 2
    echo "  Waiting for $label..."
    for ((i = 1; i <= retries; i++)); do
        if "$@" >/dev/null 2>&1; then
            ok "$label is ready"
            return 0
        fi
        sleep 2
    done
    fail "$label did not become ready after $((retries * 2))s"
    return 1
}

prometheus_target_is_up() {
    local health
    health=$(
        curl -sf "http://localhost:9090/api/v1/targets" \
            | jq -r '.data.activeTargets[]? | select(.scrapeUrl | contains(":8000")) | .health' \
            | head -n 1
    )
    [[ "$health" == "up" ]]
}

grafana_dashboards_are_provisioned() {
    local count
    count=$(curl -sf -u "admin:${GRAFANA_PASS}" "http://localhost:3000/api/search?type=dash-db" | jq '. | length')
    [[ "$count" -ge 1 ]]
}

echo "==> Starting stack"
"${COMPOSE[@]}" up -d --wait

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
wait_for_check "Prometheus target" 30 prometheus_target_is_up

echo
echo "==> Verifying Grafana provisioned dashboard"
if wait_for_check "Grafana dashboards" 30 grafana_dashboards_are_provisioned; then
    DASH_COUNT=$(curl -sf -u "admin:${GRAFANA_PASS}" "http://localhost:3000/api/search?type=dash-db" | jq '. | length')
    ok "Grafana has $DASH_COUNT provisioned dashboard(s)"
fi

echo
echo "==> Tearing down stack"
"${COMPOSE[@]}" down -v
TEARDOWN_COMPLETE=1

echo
echo "=============================="
echo "Results: ${PASS} passed, ${FAIL} failed"
echo "=============================="

[[ "$FAIL" -eq 0 ]]
