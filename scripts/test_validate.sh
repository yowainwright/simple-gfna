#!/usr/bin/env bash
# scripts/test_validate.sh — unit tests for validate.sh
#
# No external test framework required. Run:
#   bash scripts/test_validate.sh
#
# Tests use three techniques:
#   1. Pipe assertions  — feed controlled text into pure stdin functions
#   2. Output assertions — capture stdout and compare to expected value
#   3. Function overrides — redefine curl/check_service/fetch_metrics per-test
#      to control I/O behaviour without a running stack

set -euo pipefail

SCRIPTS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "$SCRIPTS_DIR/validate.sh"

# ---------------------------------------------------------------------------
# Test framework
# ---------------------------------------------------------------------------

_pass=0
_fail=0

_pass() { printf '  [PASS] %s\n' "$1"; _pass=$((_pass + 1)); }
_fail() { printf '  [FAIL] %s — %s\n' "$1" "$2"; _fail=$((_fail + 1)); }

# Assert a pipeline of (text | function [args...]) exits 0.
assert_pipe_succeeds() {
    local desc="$1" text="$2"; shift 2
    if printf '%s\n' "$text" | "$@" &>/dev/null; then
        _pass "$desc"
    else
        _fail "$desc" "expected exit 0"
    fi
}

# Assert a pipeline of (text | function [args...]) exits non-zero.
assert_pipe_fails() {
    local desc="$1" text="$2"; shift 2
    if ! printf '%s\n' "$text" | "$@" &>/dev/null; then
        _pass "$desc"
    else
        _fail "$desc" "expected non-zero exit"
    fi
}

# Assert stdout of (text | function [args...]) equals expected.
assert_pipe_output() {
    local desc="$1" text="$2" expected="$3"; shift 3
    local actual
    actual=$(printf '%s\n' "$text" | "$@" 2>/dev/null) || true
    if [[ "$actual" == "$expected" ]]; then
        _pass "$desc"
    else
        _fail "$desc" "expected='$expected' got='$actual'"
    fi
}

# Assert a plain function call (no stdin) exits 0.
assert_succeeds() {
    local desc="$1"; shift
    if "$@" &>/dev/null; then
        _pass "$desc"
    else
        _fail "$desc" "expected exit 0"
    fi
}

# Assert a plain function call exits non-zero.
assert_fails() {
    local desc="$1"; shift
    if ! "$@" &>/dev/null; then
        _pass "$desc"
    else
        _fail "$desc" "expected non-zero exit"
    fi
}

# Assert stdout of a plain function call equals expected.
assert_output() {
    local desc="$1" expected="$2"; shift 2
    local actual
    actual=$("$@" 2>/dev/null) || true
    if [[ "$actual" == "$expected" ]]; then
        _pass "$desc"
    else
        _fail "$desc" "expected='$expected' got='$actual'"
    fi
}

# ---------------------------------------------------------------------------
# metric_is_present
# ---------------------------------------------------------------------------

test_metric_is_present__finds_metric() {
    assert_pipe_succeeds \
        "metric_is_present: finds metric in text" \
        'orders_created_total{status="created"} 3.0' \
        metric_is_present "orders_created_total"
}

test_metric_is_present__returns_false_when_absent() {
    assert_pipe_fails \
        "metric_is_present: returns false when metric absent" \
        'some_other_metric 1.0' \
        metric_is_present "orders_created_total"
}

test_metric_is_present__ignores_comment_lines() {
    assert_pipe_fails \
        "metric_is_present: ignores comment lines" \
        '# HELP orders_created_total description here' \
        metric_is_present "orders_created_total"
}

test_metric_is_present__ignores_help_and_type_lines() {
    assert_pipe_fails \
        "metric_is_present: ignores TYPE lines" \
        '# TYPE orders_created_total counter' \
        metric_is_present "orders_created_total"
}

# ---------------------------------------------------------------------------
# parse_counter_value
# ---------------------------------------------------------------------------

test_parse_counter_value__extracts_float() {
    assert_pipe_output \
        "parse_counter_value: extracts plain float" \
        'orders_created_total 7.0' \
        "7.0" \
        parse_counter_value "orders_created_total"
}

test_parse_counter_value__extracts_with_label() {
    assert_pipe_output \
        "parse_counter_value: matches label key/value" \
        'orders_created_total{status="created"} 3.0
orders_created_total{status="rejected"} 1.0' \
        "3.0" \
        parse_counter_value "orders_created_total" "status" "created"
}

test_parse_counter_value__returns_empty_when_label_absent() {
    assert_pipe_output \
        "parse_counter_value: returns empty when label value absent" \
        'orders_created_total{status="created"} 3.0' \
        "" \
        parse_counter_value "orders_created_total" "status" "rejected"
}

test_parse_counter_value__skips_comment_lines() {
    assert_pipe_output \
        "parse_counter_value: skips comment lines" \
        '# orders_created_total 99.0
orders_created_total 5.0' \
        "5.0" \
        parse_counter_value "orders_created_total"
}

test_parse_counter_value__returns_first_match() {
    assert_pipe_output \
        "parse_counter_value: returns first match when multiple present" \
        'django_requests_total{method="GET"} 10.0
django_requests_total{method="POST"} 2.0' \
        "10.0" \
        parse_counter_value "django_requests_total" "method" "GET"
}

# ---------------------------------------------------------------------------
# counter_is_positive
# ---------------------------------------------------------------------------

test_counter_is_positive__true_when_value_gt_zero() {
    assert_pipe_succeeds \
        "counter_is_positive: returns 0 when value > 0" \
        'orders_created_total{status="created"} 5.0' \
        counter_is_positive "orders_created_total" "status" "created"
}

test_counter_is_positive__false_when_value_zero() {
    assert_pipe_fails \
        "counter_is_positive: returns non-zero when value is 0" \
        'orders_created_total{status="created"} 0.0' \
        counter_is_positive "orders_created_total" "status" "created"
}

test_counter_is_positive__false_when_metric_absent() {
    assert_pipe_fails \
        "counter_is_positive: returns non-zero when metric absent" \
        'some_other_metric 5.0' \
        counter_is_positive "orders_created_total"
}

# ---------------------------------------------------------------------------
# check_service — override curl to control HTTP behaviour
# ---------------------------------------------------------------------------

test_check_service__succeeds_when_curl_exits_0() {
    curl() { return 0; }
    assert_succeeds \
        "check_service: returns 0 when curl exits 0" \
        check_service "http://localhost:8000/api/health/"
    unset -f curl
}

test_check_service__fails_when_curl_exits_nonzero() {
    curl() { return 6; }  # 6 = could not resolve host
    assert_fails \
        "check_service: returns non-zero when curl fails" \
        check_service "http://localhost:8000/api/health/"
    unset -f curl
}

# ---------------------------------------------------------------------------
# fetch_metrics — override curl to return controlled metrics text
# ---------------------------------------------------------------------------

test_fetch_metrics__returns_curl_body() {
    curl() { printf 'orders_created_total 3.0\n'; }
    assert_output \
        "fetch_metrics: returns curl response body" \
        "orders_created_total 3.0" \
        fetch_metrics "http://localhost:8000"
    unset -f curl
}

test_fetch_metrics__strips_trailing_slash_from_base_url() {
    local called_url=""
    curl() { called_url="$*"; printf 'metric 1.0\n'; }
    fetch_metrics "http://localhost:8000/" > /dev/null
    if [[ "$called_url" == *"http://localhost:8000/metrics"* ]]; then
        _pass "fetch_metrics: strips trailing slash before appending /metrics"
    else
        _fail "fetch_metrics: strips trailing slash" "called with: $called_url"
    fi
    unset -f curl
}

# ---------------------------------------------------------------------------
# seed_order_metric — override curl to simulate POST behaviour
# ---------------------------------------------------------------------------

test_seed_order_metric__succeeds_on_http_response() {
    curl() { return 0; }
    assert_succeeds \
        "seed_order_metric: returns 0 when curl gets a successful HTTP response" \
        seed_order_metric "http://localhost:8000"
    unset -f curl
}

test_seed_order_metric__fails_when_curl_errors() {
    curl() { return 7; }  # 7 = failed to connect
    assert_fails \
        "seed_order_metric: returns non-zero when every POST attempt fails" \
        seed_order_metric "http://localhost:8000"
    unset -f curl
}

test_seed_order_metric__retries_until_a_post_succeeds() {
    local calls=0
    curl() {
        calls=$((calls + 1))
        [[ $calls -eq 3 ]]
    }

    if seed_order_metric "http://localhost:8000" && [[ $calls -eq 3 ]]; then
        _pass "seed_order_metric: retries until a POST succeeds"
    else
        _fail "seed_order_metric: retries until a POST succeeds" \
            "expected 3 curl calls, got $calls"
    fi

    unset -f curl
}

# ---------------------------------------------------------------------------
# validate_stack — override check_service + fetch_metrics per scenario
# ---------------------------------------------------------------------------

_healthy_metrics='django_http_requests_total_by_method_total{method="GET"} 10.0
orders_created_total{status="created"} 3.0'

test_validate_stack__all_pass_when_stack_healthy() {
    check_service() { return 0; }
    seed_order_metric() { return 0; }
    fetch_metrics() { printf '%s\n' "$_healthy_metrics"; }

    local output
    output=$(validate_stack "http://localhost:8000")

    if printf '%s' "$output" | grep -q "0 failed"; then
        _pass "validate_stack: all checks pass on healthy stack"
    else
        _fail "validate_stack: all checks pass on healthy stack" \
            "$(printf '%s' "$output" | grep failed)"
    fi

    unset -f check_service seed_order_metric fetch_metrics
}

test_validate_stack__fails_when_service_unreachable() {
    check_service() { return 1; }
    seed_order_metric() { return 0; }
    fetch_metrics() { printf '%s\n' "$_healthy_metrics"; }

    local output
    output=$(validate_stack "http://localhost:8000" || true)

    if printf '%s' "$output" | grep -q "\[FAIL\]"; then
        _pass "validate_stack: reports failures when service unreachable"
    else
        _fail "validate_stack: reports failures when service unreachable" \
            "no FAIL lines in output"
    fi

    unset -f check_service seed_order_metric fetch_metrics
}

test_validate_stack__fails_when_metrics_empty() {
    check_service() { return 0; }
    seed_order_metric() { return 0; }
    fetch_metrics() { printf ''; }

    local output
    output=$(validate_stack "http://localhost:8000" || true)

    if printf '%s' "$output" | grep -q "\[FAIL\]"; then
        _pass "validate_stack: reports failures when metrics empty"
    else
        _fail "validate_stack: reports failures when metrics empty" \
            "no FAIL lines in output"
    fi

    unset -f check_service seed_order_metric fetch_metrics
}

test_validate_stack__fails_when_order_probe_fails() {
    check_service() { return 0; }
    seed_order_metric() { return 7; }
    fetch_metrics() { printf '%s\n' "$_healthy_metrics"; }

    local output
    output=$(validate_stack "http://localhost:8000" || true)

    if printf '%s' "$output" | grep -q "\[FAIL\] order probe accepted"; then
        _pass "validate_stack: reports failure when order probe cannot be sent"
    else
        _fail "validate_stack: reports failure when order probe cannot be sent" \
            "missing order probe failure"
    fi

    unset -f check_service seed_order_metric fetch_metrics
}

# ---------------------------------------------------------------------------
# Runner — discovers and executes every function prefixed with test_
# ---------------------------------------------------------------------------

main() {
    printf '\nrunning validate.sh tests\n\n'

    local test_fn
    while IFS= read -r test_fn; do
        "$test_fn"
    done < <(declare -F | awk '{print $3}' | grep '^test_' | sort)

    printf '\n%d passed, %d failed\n' "$_pass" "$_fail"
    [[ $_fail -eq 0 ]]
}

main "$@"
