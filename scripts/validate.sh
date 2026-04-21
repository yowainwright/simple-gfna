#!/usr/bin/env bash
# scripts/validate.sh — validate a running simple-grafana stack.
#
# Pure functions read Prometheus text from stdin so they compose naturally
# with pipes and can be tested without any HTTP mocking.
# I/O functions (check_service, fetch_metrics) wrap curl so tests can
# override them by redefining the function.
#
# Run directly:
#   bash scripts/validate.sh
#   bash scripts/validate.sh --base-url http://host:8000
#
# Source in tests:
#   source scripts/validate.sh

set -euo pipefail

# ---------------------------------------------------------------------------
# Pure functions — stdin in, exit-code or stdout out, zero side effects.
# Export each so they survive into subshells (used by validate_stack).
# ---------------------------------------------------------------------------

# Return 0 if any non-comment line in stdin contains the metric name.
#
# Usage:
#   echo "$metrics_text" | metric_is_present "orders_created_total"
metric_is_present() {
    local metric="$1"
    grep -v '^#' | grep -q "$metric"
}
export -f metric_is_present

# Echo the float value of the first matching data line, or nothing if absent.
# An optional label key/value narrows the match.
#
# Usage:
#   echo "$metrics_text" | parse_counter_value "metric"
#   echo "$metrics_text" | parse_counter_value "metric" "label" "value"
parse_counter_value() {
    local metric="$1"
    local label="${2:-}"
    local label_value="${3:-}"

    local pattern="$metric"
    [[ -n "$label" ]] && pattern="${pattern}.*${label}=\"${label_value}\""

    grep -v '^#' | grep -E "$pattern" | awk '{print $NF}' | head -1
}
export -f parse_counter_value

# Return 0 if the counter exists and its value is greater than zero.
#
# Usage:
#   echo "$metrics_text" | counter_is_positive "metric"
#   echo "$metrics_text" | counter_is_positive "metric" "label" "value"
counter_is_positive() {
    local metric="$1"
    local label="${2:-}"
    local label_value="${3:-}"

    local value
    value=$(parse_counter_value "$metric" "$label" "$label_value")
    [[ -n "$value" ]] && awk "BEGIN { exit !($value > 0) }"
}
export -f counter_is_positive

# ---------------------------------------------------------------------------
# I/O functions — thin curl wrappers. Override in tests to mock HTTP.
# ---------------------------------------------------------------------------

# Return 0 if a GET to url responds 2xx.
#
# Usage:
#   check_service "http://localhost:8000/api/health/"
check_service() {
    local url="$1"
    curl -sf --max-time 5 "$url" -o /dev/null
}

# Echo the Prometheus text body from /metrics.
#
# Usage:
#   fetch_metrics "http://localhost:8000"
fetch_metrics() {
    local base_url="${1%/}"
    curl -sf --max-time 5 "${base_url}/metrics"
}

# Send one valid order request so the labeled counter is materialized in /metrics.
#
# Usage:
#   seed_order_metric "http://localhost:8000"
seed_order_metric() {
    local base_url="${1%/}"
    local attempt
    for attempt in 1 2 3 4 5; do
        if curl -fs --max-time 5 \
            -H "Content-Type: application/json" \
            -d '{"item":"validation-probe"}' \
            "${base_url}/api/orders/" \
            -o /dev/null; then
            return 0
        fi
    done
    return 1
}

# ---------------------------------------------------------------------------
# Validation suite — override check_service / fetch_metrics to test.
# ---------------------------------------------------------------------------

# Run all checks against a running stack. Print PASS/FAIL per check.
# Returns 1 if any check fails.
#
# Usage:
#   validate_stack "http://localhost:8000"
validate_stack() {
    local base_url="${1:-http://localhost:8000}"
    local pass=0 fail=0
    local metrics

    _check() {
        local label="$1"; shift
        if "$@" 2>/dev/null; then
            printf '  [PASS] %s\n' "$label"; pass=$((pass + 1))
        else
            printf '  [FAIL] %s\n' "$label"; fail=$((fail + 1))
        fi
    }

    _metric_present() {
        grep -v '^#' <<< "$metrics" | grep -q "$1"
    }

    _counter_gt_zero() {
        local val
        val=$(grep -v '^#' <<< "$metrics" \
            | grep "$1" | grep "${2}=\"${3}\"" \
            | awk '{print $NF}' | head -1)
        [[ -n "$val" ]] && awk "BEGIN { exit !($val > 0) }"
    }

    _check "django health"           check_service "${base_url}/api/health/"
    _check "metrics endpoint"        check_service "${base_url}/metrics"
    _check "order probe accepted"    seed_order_metric "$base_url"

    metrics=$(fetch_metrics "$base_url" 2>/dev/null || true)

    _check "request counter present" _metric_present "django_http_requests_total_by_method_total"
    _check "orders counter present"  _metric_present "orders_created_total"
    _check "GET requests > 0"        _counter_gt_zero "django_http_requests_total_by_method_total" "method" "GET"

    printf '\n%d passed, %d failed\n' "$pass" "$fail"
    [[ $fail -eq 0 ]]
}

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

main() {
    local base_url="http://localhost:8000"
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --base-url) base_url="$2"; shift 2 ;;
            *) printf 'Unknown argument: %s\n' "$1" >&2; exit 1 ;;
        esac
    done
    validate_stack "$base_url"
}

if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi
