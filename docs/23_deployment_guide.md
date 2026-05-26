# AIS-RTS Production Deployment Guide

## Overview

This guide covers deploying AIS-RTS in production environments: local servers, cloud VMs, and containerized platforms.

## Architecture

```
┌──────────────────────────────────────────────────────┐
│  Docker Compose (recommended)                         │
│                                                      │
│  ┌──────────┐  ┌───────────┐  ┌───────────────────┐ │
│  │ Backend  │  │ Frontend   │  │ Webhook           │ │
│  │ :8000    │  │ :3000      │  │ :8099 (optional)  │ │
│  │ MCP +    │  │ Next.js    │  │ Git push → re-    │ │
│  │ Pipeline │  │ Dashboard  │  │ extraction        │ │
│  └────┬─────┘  └───────────┘  └───────────────────┘ │
│       │                                               │
│  ┌────▼────────────────────────────────────────────┐ │
│  │  ais_rts_data (Docker volume)                   │ │
│  │  ├── extracted/    (JSON contracts)             │ │
│  │  ├── graph/        (Kùzu database)             │ │
│  │  ├── tracking/     (metrics + snapshots)       │ │
│  │  └── ...                                       │ │
│  └─────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────┘
```

The Kùzu graph database is embedded in the backend — it's file-based and doesn't need a separate service. Data persists via a Docker volume.

## Quick Deploy with Docker Compose

```bash
# 1. Clone and configure
git clone https://github.com/4waymedia/ais-rts.git
cd ais-rts
cp .env.example .env
# Edit .env: set AIS_RTS_WEBHOOK_SECRET to a random string

# 2. Start all services
docker compose up -d

# 3. Run the initial extraction + graph build
docker compose exec backend ais-rts analyze --data-root /app/data
docker compose exec backend ais-rts project --data-root /app/data

# 4. Verify
curl http://localhost:8080/health
open http://localhost:3000
```

## Running Individual Services

```bash
# Core services (backend + frontend)
docker compose up -d

# With webhook server
docker compose --profile webhook up -d

# With health monitor (6-hour cron)
docker compose --profile monitor up -d

# Everything
docker compose --profile full up -d
```

## Health Checks

The health check server runs on port 8080:

| Endpoint | Purpose | HTTP Status |
|----------|---------|-------------|
| `GET /health` | Full status + metrics | 200 |
| `GET /ready` | Readiness probe (graph built?) | 200 / 503 |
| `GET /live` | Liveness probe (process alive?) | 200 |

Docker health checks are configured in `docker-compose.yml` for all services.

### Using for Load Balancers / Orchestrators

```bash
# Kubernetes liveness probe
livenessProbe:
  httpGet:
    path: /live
    port: 8080

# Kubernetes readiness probe
readinessProbe:
  httpGet:
    path: /ready
    port: 8080
```

## Local (Non-Docker) Deployment

```bash
# Backend
python -m venv venv
source venv/bin/activate
pip install -e ".[all]"
ais-rts analyze
ais-rts project
python -m src.mcp.ais_rts_server &

# Health check
python -m src.cli.deploy health --port 8080 &

# Frontend
cd frontend
npm install
npm run build
npm start
```

## Environment Variables

| Variable | Default | Purpose |
|----------|---------|---------|
| `AIS_RTS_DATA_ROOT` | `./data` | Path to extracted/graph/tracking data |
| `AIS_RTS_ENV` | `production` | Environment label (production, staging, local) |
| `AIS_RTS_WEBHOOK_SECRET` | `""` | HMAC/token secret for webhook server |
| `AIS_RTS_STRICT` | `0` | Block commits on validation failure |
| `PYTHONUNBUFFERED` | `1` | Disable stdout buffering for Docker logs |

## Security Checklist

- [ ] Set `AIS_RTS_WEBHOOK_SECRET` to a randomly generated string
- [ ] Bind webhook server to internal network only (not `0.0.0.0`)
- [ ] Run behind a reverse proxy (nginx, Caddy) with HTTPS
- [ ] Set up firewall rules: only expose ports 3000, 8000, 8080 as needed
- [ ] Use Docker secrets or a vault for production secrets
- [ ] Rotate `AIS_RTS_WEBHOOK_SECRET` periodically
- [ ] Enable Docker content trust (`DOCKER_CONTENT_TRUST=1`)

## Monitoring

### Built-in Health Monitor

```bash
docker compose --profile monitor up -d
```

Runs every 6 hours, checking pipeline freshness and logging status to the container logs.

### External Monitoring (Prometheus-style)

The `/health` endpoint returns JSON suitable for scraping:

```json
{
  "service": "AIS-RTS",
  "version": "1.0.0",
  "status": "healthy",
  "graph": {
    "exists": true,
    "age_hours": 2.5,
    "status": "fresh"
  },
  "extraction": {
    "exists": true,
    "age_hours": 2.5,
    "file_count": 17
  },
  "pipeline": {
    "total_runs": 42,
    "success_rate": 0.95
  }
}
```

## Backup & Restore

```bash
# Backup the data volume
docker compose exec backend ais-rts backup create
tar -czf ais-rts-backup-$(date +%Y%m%d).tar.gz data/

# Restore
tar -xzf ais-rts-backup-20260101.tar.gz
docker compose down
docker compose up -d
```

## Upgrading

```bash
git pull origin main
docker compose build --no-cache
docker compose down
docker compose up -d
docker compose exec backend ais-rts analyze --data-root /app/data
docker compose exec backend ais-rts project --data-root /app/data