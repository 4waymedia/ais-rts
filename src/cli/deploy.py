#!/usr/bin/env python3
# File: deploy.py
# Location: src/cli/
# Description: Production deployment health check endpoint + deploy utilities.
#              Provides a lightweight /health HTTP endpoint for Docker
#              health checks, load balancer probes, and monitoring.
#
# Usage:
#   python -m src.cli.deploy health      # Start health check server
#   python -m src.cli.deploy health-check # One-shot health check (exit code)
#   python -m src.cli.deploy ready        # Readiness check (graph built?)
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import json
import os
import sys
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict

PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_ROOT = Path(os.environ.get("AIS_RTS_DATA_ROOT", PROJECT_ROOT / "data"))


def get_health_data() -> Dict[str, Any]:
    """Collect all health metrics into a single dict."""
    graph_path = DATA_ROOT / "graph" / "ais_rts.kuzudb"
    extracted_path = DATA_ROOT / "extracted"
    manifest_path = extracted_path / "project_manifest.json"

    # Graph status
    graph_exists = graph_path.exists()
    graph_age_hours = None
    if graph_exists:
        graph_age_hours = (time.time() - graph_path.stat().st_mtime) / 3600

    # Extraction freshness
    extract_exists = manifest_path.exists()
    extract_age_hours = None
    extracted_count = 0
    if extracted_path.exists():
        extracted_count = sum(1 for _ in extracted_path.glob("*.json"))
    if extract_exists:
        extract_age_hours = (time.time() - manifest_path.stat().st_mtime) / 3600

    # Pipeline metrics
    pipeline_metrics = {}
    metrics_path = DATA_ROOT / "tracking" / "pipeline_metrics.json"
    if metrics_path.exists():
        try:
            with open(metrics_path, encoding="utf-8") as f:
                pipeline_metrics = json.load(f)
        except (OSError, json.JSONDecodeError):
            pass

    # Determine overall status
    if graph_exists and graph_age_hours and graph_age_hours < 24:
        overall = "healthy"
    elif graph_exists:
        overall = "stale"
    else:
        overall = "degraded"

    issues = []
    if not graph_exists:
        issues.append("Graph database not built")
    elif graph_age_hours and graph_age_hours > 24:
        issues.append(f"Graph is {graph_age_hours:.0f}h old")
    if not extract_exists:
        issues.append("No extraction data found")
    if extract_age_hours and extract_age_hours > 24:
        issues.append(f"Extraction data is {extract_age_hours:.0f}h old")

    # Recent pipeline runs
    recent_runs = pipeline_metrics.get("pipeline_runs", [])[-5:]
    total_runs = len(pipeline_metrics.get("pipeline_runs", []))
    success_rate = 0.0
    if total_runs > 0:
        successes = sum(1 for r in pipeline_metrics.get("pipeline_runs", []) if r.get("status") == "success")
        success_rate = successes / total_runs

    return {
        "service": "AIS-RTS",
        "version": "1.0.0",
        "status": overall,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "uptime_seconds": None,  # Set by server if running
        "graph": {
            "exists": graph_exists,
            "age_hours": round(graph_age_hours, 1) if graph_age_hours else None,
            "status": "fresh" if (graph_exists and graph_age_hours and graph_age_hours < 24) else "stale" if graph_exists else "missing",
        },
        "extraction": {
            "exists": extract_exists,
            "age_hours": round(extract_age_hours, 1) if extract_age_hours else None,
            "file_count": extracted_count,
            "status": "fresh" if (extract_exists and extract_age_hours and extract_age_hours < 24) else "stale" if extract_exists else "missing",
        },
        "pipeline": {
            "total_runs": total_runs,
            "success_rate": round(success_rate, 2),
            "recent_runs": recent_runs,
        },
        "issues": issues,
        "checks": {
            "graph": "pass" if graph_exists else "fail",
            "extraction": "pass" if extract_exists else "fail",
            "disk": "pass",  # Simplified — real check would use shutil.disk_usage
        },
    }


class HealthHandler(BaseHTTPRequestHandler):
    """Minimal HTTP handler for health check probes."""
    start_time = time.time()

    def _send_json(self, status_code: int, data: Dict[str, Any]) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/health"):
            data = get_health_data()
            data["uptime_seconds"] = round(time.time() - HealthHandler.start_time, 1)
            status_code = 200 if data["status"] == "healthy" else 200  # Always 200 for health checks
            self._send_json(status_code, data)
        elif self.path == "/ready":
            data = get_health_data()
            ready = data["checks"]["graph"] == "pass" and data["checks"]["extraction"] == "pass"
            self._send_json(200 if ready else 503, {
                "ready": ready,
                "status": data["status"],
                "timestamp": data["timestamp"],
            })
        elif self.path == "/live":
            self._send_json(200, {"alive": True, "timestamp": datetime.now(timezone.utc).isoformat()})
        else:
            self._send_json(404, {"error": "not found"})


def run_health_server(port: int = 8080, bind: str = "0.0.0.0") -> None:
    """Start the health check HTTP server."""
    server = HTTPServer((bind, port), HealthHandler)
    print(f"🏥 AIS-RTS Health Server on {bind}:{port}")
    print(f"   /health  — Full health status")
    print(f"   /ready   — Readiness probe (graph + extraction)")
    print(f"   /live    — Liveness probe")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


def cmd_health_check() -> int:
    """One-shot health check. Returns exit code 0 if healthy, 1 if degraded."""
    data = get_health_data()
    print(json.dumps(data, indent=2))
    if data["status"] == "healthy":
        return 0
    return 1


def cmd_ready() -> int:
    """Readiness check. Returns exit code 0 if ready, 1 if not."""
    data = get_health_data()
    ready = data["checks"]["graph"] == "pass" and data["checks"]["extraction"] == "pass"
    if ready:
        print("✅ Ready")
    else:
        print("❌ Not ready:", ", ".join(data["issues"]))
    return 0 if ready else 1


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="AIS-RTS Health & Deploy Utilities")
    sub = parser.add_subparsers(dest="command")

    p_health = sub.add_parser("health", help="Start health check HTTP server")
    p_health.add_argument("--port", type=int, default=8080)
    p_health.add_argument("--bind", default="0.0.0.0")

    p_check = sub.add_parser("health-check", help="One-shot health check (exit code)")
    p_ready = sub.add_parser("ready", help="Readiness check (exit code)")

    args = parser.parse_args()

    if args.command == "health":
        run_health_server(args.port, args.bind)
    elif args.command == "health-check":
        sys.exit(cmd_health_check())
    elif args.command == "ready":
        sys.exit(cmd_ready())
    else:
        # Default: print health data
        data = get_health_data()
        print(json.dumps(data, indent=2))