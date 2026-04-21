# Agents

This project uses [Claude Code](https://claude.ai/code) for development.

## MCP servers

No project-specific MCP servers are configured. Claude Code's built-in tools (file read/write, bash, search) are sufficient for this codebase.

## Useful prompts

**Bring up the stack and verify it's working**
> Start the docker stack, generate some traffic, and confirm Prometheus has data

**Update a dashboard panel**
> The error rate panel in opts/gfna/provisioning/dashboards/django_overview.json — update the PromQL to also include 5xx errors separately from 4xx

**Add a new endpoint**
> Add a GET /api/inventory/ endpoint to app/demo/views.py that returns mock inventory data with ~200ms latency, and add it to the traffic generator

## Project layout reference

```
app/          Django project — the thing being observed
opts/
  docker/     Dockerfile + compose.yml + compose.prod.yml
  prom/       Prometheus scrape config
  gfna/       Grafana provisioning (datasource + dashboard JSON)
  caddy/      Production reverse proxy config
scripts/      Traffic generator + smoke test
```
