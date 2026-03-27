# simple-gfna

A minimal, self-contained demo of the Django → Prometheus → Grafana observability pipeline.
Built as a reference for engineers who are comfortable with Django but new to metrics and dashboards.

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
3. Prometheus scrapes `/metrics` every 15 s and stores the time-series (3-day retention keeps costs minimal).
4. Grafana queries Prometheus via PromQL and renders pre-provisioned dashboards — no manual setup after `mise run up`.

No separate metrics exporter, no OTel collector, no sidecars.

## Quick start

```bash
# 1. Install mise (if needed): https://mise.jdx.dev/getting-started.html
#    Then install project tools (Python 3.13) and sync dependencies:
mise install
cd django_app && uv sync && cd ..

# 2. Start the stack (copies .env.example → .env on first run)
mise run up

# 3. In a second terminal, generate traffic so the dashboards populate immediately
mise run traffic
```

Open **http://localhost:3000** (admin / admin) → **Django Overview** dashboard.

| Service    | URL                         |
|------------|-----------------------------|
| Django API | http://localhost:8000/api/  |
| Metrics    | http://localhost:8000/metrics |
| Prometheus | http://localhost:9090       |
| Grafana    | http://localhost:3000       |

## Mock API endpoints

| Endpoint              | Behaviour                                              |
|-----------------------|--------------------------------------------------------|
| `GET /api/health/`    | Always 200, fast. Good baseline panel.                 |
| `GET /api/users/`     | 200 with mock list, 10–100 ms random latency.          |
| `POST /api/orders/`   | 201 created; ~5 % random 400 to generate error noise.  |
| `GET /api/products/<id>/` | 200 for ids 1-3; ~10 % random 404.               |
| `GET /api/slow/`      | Always 200, 500 ms–2 s sleep. Creates a latency spike. |

## Dashboard panels

All panels refresh every 10 s.

| Panel                        | PromQL highlight                                                 |
|------------------------------|------------------------------------------------------------------|
| Request Rate by Method       | `rate(django_http_requests_total_by_method_total[1m])`          |
| Error Rate %                 | ratio of 4xx+5xx to total responses                             |
| Latency p50 / p95 / p99      | `histogram_quantile(0.95, …django_http_requests_latency…)`      |
| Request Rate by Endpoint     | `rate(…by_view_transport_method…[5m])` broken by `view` label   |
| Response Status Distribution | pie chart of `django_http_responses_total_by_status_total`      |
| Orders Created (custom)      | `orders_created_total` — demonstrates manual counter usage      |

## Running tests

```bash
mise run test          # pytest unit + metrics tests
mise run smoke         # full stack smoke test (docker compose up → verify → down)
```

## Project layout

```
simple-gfna/
├── django_app/           Django project (views, settings, Dockerfile)
│   ├── config/           Django config package (settings, urls, wsgi)
│   ├── demo/             Mock API views
│   └── tests/            pytest tests
├── prometheus/           prometheus.yml scrape config
├── grafana/
│   └── provisioning/     Auto-provisioned datasource + dashboard JSON
├── caddy/                Caddyfile for production HTTPS
├── scripts/
│   ├── generate_traffic.sh   Curl loop that populates dashboards
│   └── smoke_test.sh         End-to-end CI check
├── docker-compose.yml        Development stack
└── docker-compose.prod.yml   Production overrides (Caddy, restart policies)
```

---

## Deploying to AWS

Estimated cost: **~$13 / month** (EC2 t4g.small + 8 GB EBS + Route 53 hosted zone).
Prometheus is configured to keep only 3 days of data, so storage stays well under 1 GB.

### 1. Launch an EC2 instance

- **AMI**: Amazon Linux 2023 or Ubuntu 24.04 LTS (ARM64)
- **Instance type**: `t4g.small` (2 vCPU, 2 GB RAM) — comfortably runs all four containers
- **Storage**: 8 GB gp3
- **Security group**: open ports 80 and 443 inbound; SSH from your IP only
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

### 3. Deploy the app

```bash
git clone https://github.com/youruser/simple-gfna.git
cd simple-gfna

# Edit .env — use strong passwords for production
cp .env.example .env
nano .env   # set DJANGO_SECRET_KEY, GRAFANA_ADMIN_PASSWORD, DJANGO_DEBUG=false

# Edit the Caddyfile with your real domain
nano caddy/Caddyfile
```

### 4. DNS

Create two **A records** pointing at your Elastic IP:

```
yourdomain.com          A  <elastic-ip>
grafana.yourdomain.com  A  <elastic-ip>
```

Wait for DNS to propagate (~5 minutes for Route 53).

### 5. Start the production stack

```bash
mise run deploy
# Caddy automatically obtains TLS certificates on first request
```

Grafana is now accessible at `https://grafana.yourdomain.com` — login with the credentials from `.env`.

### Connecting to a real Django project

The integration is three changes:

```python
# settings.py
INSTALLED_APPS = [
    "django_prometheus",
    ...
]

MIDDLEWARE = [
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    ...  # your existing middleware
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

That's it. Prometheus starts collecting request/response/latency data with no further code changes.

For **custom business metrics** (counters, histograms, gauges), use `prometheus_client` directly — see `demo/views.py` for an example with `orders_created_total`.

---

## Production considerations

This demo intentionally keeps things simple. For a production system consider:

| Concern | This demo | Production upgrade |
|---|---|---|
| Metrics pipeline | `django-prometheus` only | Add [OpenTelemetry](https://opentelemetry.io/docs/languages/python/) for traces + logs + metrics in one SDK |
| Grafana hosting | Self-hosted on EC2 | [Grafana Cloud free tier](https://grafana.com/products/cloud/) (10k series, 14-day retention) |
| Secrets | `.env` file | AWS Secrets Manager or Parameter Store |
| Alerting | None | Grafana alerting rules or Prometheus Alertmanager |
| Multi-worker gunicorn | `workers=1` | Set `prometheus_multiproc_dir` env var and use `PROMETHEUS_MULTIPROC_MODE=true` |
| Django in production | `DEBUG=false` + set `ALLOWED_HOSTS` | Also add proper logging, HSTS, and rate limiting |
