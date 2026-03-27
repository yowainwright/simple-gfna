#!/usr/bin/env bash
# Generates realistic mixed traffic against the Django demo app.
# Run this while the stack is up to populate the Grafana dashboards quickly.
#
# Usage:
#   ./scripts/generate_traffic.sh              # hits localhost:8000
#   BASE_URL=http://yourdomain.com ./scripts/generate_traffic.sh

set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
ENDPOINTS=(
    "GET /api/health/"
    "GET /api/users/"
    "GET /api/products/1/"
    "GET /api/products/2/"
    "GET /api/products/999/"  # triggers occasional 404
    "GET /api/slow/"
    "POST /api/orders/"
)

echo "Sending traffic to $BASE_URL — press Ctrl+C to stop"

while true; do
    entry="${ENDPOINTS[$RANDOM % ${#ENDPOINTS[@]}]}"
    method="${entry%% *}"
    path="${entry#* }"

    if [[ "$method" == "POST" ]]; then
        curl -s -o /dev/null \
            -X POST \
            -H "Content-Type: application/json" \
            -d '{"item":"widget"}' \
            "${BASE_URL}${path}"
    else
        curl -s -o /dev/null "${BASE_URL}${path}"
    fi

    sleep "0.$(( RANDOM % 8 + 1 ))"
done
