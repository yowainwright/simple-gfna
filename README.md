# simple-grafana

A minimal, self-contained demo of the Django → Prometheus → Grafana observability pipeline.
Built for Django engineers who are comfortable with the framework but new to metrics and dashboards.

**What you'll learn:**
- How `django-prometheus` instruments requests with zero view-level code
- How Prometheus scrapes, stores, and queries time-series data
- How to write PromQL for rate, error-rate, and latency percentile panels
- How to add a custom business metric (counter) alongside the automatic ones

---

## Architecture

```mermaid
flowchart LR
    subgraph requests["Incoming traffic"]
        client(("Browser /\nTraffic gen"))
    end

    subgraph django["Django :8000"]
        mw["PrometheusBeforeMiddleware\nPrometheusAfterMiddleware"]
        views["API views\n/api/health\n/api/users\n/api/orders\n/api/products\n/api/slow"]
        metrics_ep["/metrics endpoint"]
        counter[("In-memory\ncounters &\nhistograms")]
    end

    subgraph observability["Observability stack"]
        prom["Prometheus :9090\nscrapes every 15s\n3-day retention"]
        grafana["Grafana :3000\npre-provisioned\ndashboards"]
    end

    subgraph prod["Production only"]
        caddy["Caddy :443\nauto-TLS\nsubdomain routing"]
    end

    client -->|HTTP request| mw
    mw --> views
    mw -->|records latency\nstatus · method · view| counter
    counter --> metrics_ep
    prom -->|scrapes /metrics| metrics_ep
    grafana -->|PromQL queries| prom
    caddy -->|grafana.yourdomain.com| grafana
    caddy -->|yourdomain.com| mw
```

**How data flows:**

1. Every request passes through `django-prometheus` middleware, which records latency, method, status code, and view name as in-memory Prometheus metrics — zero extra code in your views.
2. `GET /metrics` on Django returns all those metrics in Prometheus text format.
3. Prometheus scrapes `/metrics` every 15 s and stores the time-series (3-day retention).
4. Grafana queries Prometheus via PromQL and renders pre-provisioned dashboards — no manual setup after `mise run up`.

---

## Prerequisites

Install these before cloning:

| Tool | Purpose | Install |
|------|---------|---------|
| **Docker** + Compose plugin | Runs the full stack | [docs.docker.com](https://docs.docker.com/get-docker/) |
| **mise** | Installs Python 3.13, uv, and runs tasks | [mise.jdx.dev](https://mise.jdx.dev/getting-started.html) |
| **1Password CLI (`op`)** | Optional: resolves the committed `.env.example` secret references for `mise run up/e2e/deploy/smoke` | [developer.1password.com](https://developer.1password.com/docs/cli/get-started/) |

> **No 1Password?** See [Without 1Password](#without-1password) below.

---

## Quick start

```bash
# 1. Clone and install tools
git clone https://github.com/yowainwright/simple-grafana.git
cd simple-grafana
mise install          # installs Python 3.13 + uv

# 2. Install git hooks (one-time)
mise run setup

# 3. If you're using 1Password, create the vault item referenced by .env.example
op item create --vault Private --category login --title "simple-grafana" \
  "django-secret-key=$(python3 -c 'import secrets; print(secrets.token_hex(50))')" \
  "grafana-admin-password=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')"

# 4. Start the stack
mise run up

# If you're not using 1Password, follow "Without 1Password" first.

# 5. In a second terminal, generate traffic so dashboards populate immediately
mise run traffic
```

Open **http://localhost:3000** → log in with `admin` / the password you set for `grafana-admin-password` above → **Django Overview** dashboard.

| Service | URL |
|---------|-----|
| Django API | http://localhost:8000/api/ |
| Metrics | http://localhost:8000/metrics |
| Prometheus | http://localhost:9090 |
| Grafana | http://localhost:3000 |

---

## Without 1Password

Copy the committed template to `.env`, replace the `op://` references with real values, then run Docker Compose directly:

```bash
cp .env.example .env

# Generate a secret key and pick a Grafana password
DJANGO_KEY=$(python3 -c 'import secrets; print(secrets.token_hex(50))')
GRAFANA_PASS=$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')

sed -i.bak \
  -e "s|op://Private/simple-grafana/django-secret-key|$DJANGO_KEY|" \
  -e "s|op://Private/simple-grafana/grafana-admin-password|$GRAFANA_PASS|" \
  .env

# Start the stack directly (bypasses op run)
docker compose -f opts/docker/compose.yml up -d --wait

# Generate traffic
cd app && uv run python ../scripts/generate_traffic.py
```

---

## Mock API endpoints

The demo app simulates realistic noise so dashboards show non-trivial data from the start.

| Endpoint | Behaviour |
|----------|-----------|
| `GET /api/health/` | Always 200, fast. Good baseline panel. |
| `GET /api/users/` | 200 with mock list, 10–100 ms random latency. |
| `POST /api/orders/` | 201 created; ~5 % random 400 to generate error noise. |
| `GET /api/products/<id>/` | 200 for ids 1–3; ~10 % random 404. |
| `GET /api/slow/` | Always 200, 500 ms–2 s sleep. Creates a visible latency spike. |

---

## Dashboard panels

All panels refresh every 10 s. Expect data within 30 s of starting traffic (one Prometheus scrape cycle).

| Panel | PromQL highlight |
|-------|-----------------|
| Request Rate by Method | `rate(django_http_requests_total_by_method_total[1m])` |
| Error Rate % | ratio of 4xx+5xx to total responses |
| Latency p50 / p95 / p99 | `histogram_quantile(0.95, …django_http_requests_latency…)` |
| Request Rate by Endpoint | `rate(…by_view_transport_method…[5m])` broken by `view` label |
| Response Status Distribution | pie chart of `django_http_responses_total_by_status_total` |
| Orders Created (custom) | `orders_created_total` — demonstrates manual counter instrumentation |

---

## Scenario walkthroughs

If you want general background activity, run `mise run traffic`.
If you want to see one situation at a time, open `http://localhost:3000/d/django-overview/django-overview`, stop any running traffic generator, then use one of the snippets below and wait 15-30 s for Prometheus + Grafana to refresh.

1. Healthy baseline traffic

```bash
for i in {1..25}; do
  curl -s http://localhost:8000/api/health/ > /dev/null
done
```

Look for `Request Rate by Method` to show steady `GET` traffic, `Response Status Distribution` to skew heavily toward `200`, and `Error Rate %` to stay near zero.

2. Normal read traffic with light latency

```bash
for i in {1..25}; do
  curl -s http://localhost:8000/api/users/ > /dev/null
done
```

Look for `Request Rate by Endpoint` to show the users view, and `Response Latency (p50 / p95 / p99)` to move slightly without spiking hard.

3. Successful order creation

```bash
for i in {1..15}; do
  curl -s \
    -X POST \
    -H 'Content-Type: application/json' \
    -d '{"item":"widget"}' \
    http://localhost:8000/api/orders/ > /dev/null
done
```

Look for `Orders Created (custom metric)` to rise, and `Request Rate by Method` to show `POST`. You may also see a small amount of `400` noise because the demo intentionally rejects about 5% of order requests.

4. Forced `400` errors

```bash
for i in {1..15}; do
  curl -s \
    -X POST \
    -H 'Content-Type: application/json' \
    --data 'not-json' \
    http://localhost:8000/api/orders/ > /dev/null
done
```

Look for `Error Rate %` to jump and `Response Status Distribution` to show more `400` responses.

5. Forced `404` errors

```bash
for i in {1..15}; do
  curl -s http://localhost:8000/api/products/9999/ > /dev/null
done
```

Look for `Error Rate %` and `Response Status Distribution` to show `404` activity, and `Request Rate by Endpoint` to attribute it to the product-detail view.

6. Slow responses

```bash
for i in {1..10}; do
  curl -s http://localhost:8000/api/slow/ > /dev/null
done
```

Look for a clear spike in `Response Latency (p50 / p95 / p99)`. This is the easiest way to make the latency panel visibly change on demand.

---

## Running tests

```bash
mise run test          # pytest — unit + metrics tests, 90 % coverage gate
mise run e2e           # e2e tests against a running stack (mise run up first)
mise run validate      # validate a running stack (health, metrics, counters)
mise run test:scripts  # unit tests for bash scripts (no stack required)
mise run smoke         # full smoke test: docker compose up → verify → down
```

The unit tests mock all randomness and sleeps so they run in under 1 s and never flake.
The e2e tests skip gracefully if the stack isn't running.

---

## Project layout

```
simple-grafana/
├── app/                        Django project
│   ├── config/                 Settings, urls, wsgi
│   ├── demo/                   Mock API views + custom counter
│   └── tests/
│       ├── conftest.py         Shared fixtures (no_sleep, force_pass, force_reject)
│       ├── test_views.py       Unit tests for all endpoints
│       ├── test_metrics.py     Prometheus counter and label tests
│       ├── test_settings.py    Settings module assertions
│       ├── test_urls.py        URL routing tests
│       └── e2e/                Full-stack tests (requires running stack)
├── opts/
│   ├── docker/
│   │   ├── Dockerfile          Django app image definition
│   │   ├── compose.yml         Development stack
│   │   └── compose.prod.yml    Production overrides (Caddy, restart policies)
│   ├── prom/
│   │   └── prometheus.yml      Prometheus scrape config
│   ├── gfna/
│   │   └── provisioning/       Auto-provisioned Grafana datasource + dashboard JSON
│   └── caddy/
│       └── Caddyfile           Production reverse proxy config
├── scripts/
│   ├── generate_traffic.py     RxPY traffic generator (5 endpoints, realistic intervals)
│   ├── setup.sh                Installs git hooks (pre-commit, post-merge)
│   ├── validate.sh             Validates a running stack (composable pure functions)
│   ├── test_validate.sh        Unit tests for validate.sh (no stack required)
│   └── smoke_test.sh           End-to-end CI check
├── .env                        Optional local overrides for non-1Password use (gitignored)
├── .env.example                Committed template with op:// references
└── .mise.toml                  Task definitions and tool versions
```

---

## Deploying to AWS

Estimated cost: **~$13 / month** (EC2 t4g.small + 8 GB EBS + Route 53 hosted zone).

### 1. Launch an EC2 instance

- **AMI**: Amazon Linux 2023 or Ubuntu 24.04 LTS (ARM64)
- **Instance type**: `t4g.small` (2 vCPU, 2 GB RAM)
- **Storage**: 8 GB gp3
- **Security group**: ports 80 and 443 inbound; SSH from your IP only
- Allocate and associate an **Elastic IP**

### 2. Install Docker

```bash
# Amazon Linux 2023
sudo dnf install -y docker
sudo systemctl enable --now docker
sudo usermod -aG docker ec2-user

# Docker Compose plugin
sudo mkdir -p /usr/local/lib/docker/cli-plugins
sudo curl -sSL https://github.com/docker/compose/releases/latest/download/docker-compose-linux-aarch64 \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
sudo chmod +x /usr/local/lib/docker/cli-plugins/docker-compose
```

### 3. Deploy

```bash
git clone https://github.com/yowainwright/simple-grafana.git
cd simple-grafana

# Set real values for production
cp .env.example .env
nano .env   # set DJANGO_SECRET_KEY, GRAFANA_ADMIN_PASSWORD, DJANGO_ALLOWED_HOSTS=yourdomain.com,grafana.yourdomain.com

# Update the Caddyfile with your actual domain
nano opts/caddy/Caddyfile

docker compose -f opts/docker/compose.yml -f opts/docker/compose.prod.yml up -d --wait
# Caddy automatically obtains TLS certificates on first request.
# /metrics stays private; Prometheus scrapes Django over the internal Docker network.
```

### 4. DNS

Create two **A records** pointing at your Elastic IP:

```
yourdomain.com          A  <elastic-ip>
grafana.yourdomain.com  A  <elastic-ip>
```

Grafana will be at `https://grafana.yourdomain.com` once DNS propagates (~5 min for Route 53).

---

## Connecting to a real Django project

Three changes to an existing project:

```python
# settings.py
INSTALLED_APPS = ["django_prometheus", ...]

MIDDLEWARE = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    # ... your existing middleware ...
    "django_prometheus.middleware.PrometheusAfterMiddleware",
]
```

```python
# urls.py
urlpatterns = [
    path("", include("django_prometheus.urls")),  # adds /metrics
    ...
]
```

That's it. Prometheus collects request/response/latency data with no further code changes.

For custom business metrics, use `prometheus_client` directly — `demo/views.py` shows a working example with `orders_created_total`.

---

## Production considerations

| Concern | This demo | Production upgrade |
|---------|-----------|-------------------|
| Metrics pipeline | `django-prometheus` only | Add [OpenTelemetry](https://opentelemetry.io/docs/languages/python/) for traces + logs + metrics |
| Grafana hosting | Self-hosted on EC2 | Keep Grafana self-hosted; add persistent storage, backups, and access controls |
| Secrets | `.env.example` via 1Password, or a local `.env` | AWS Secrets Manager or Parameter Store |
| Metrics exposure | Caddy blocks public `/metrics` | Keep `/metrics` internal or add auth if you must expose it |
| Alerting | None | Grafana alerting rules or Prometheus Alertmanager |
| Multi-worker gunicorn | `workers=1` | Set `prometheus_multiproc_dir` and `PROMETHEUS_MULTIPROC_MODE=true` |
| Django hardening | `DEBUG=false` + `ALLOWED_HOSTS` | Add logging, HSTS, and rate limiting |
