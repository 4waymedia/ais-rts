#!/usr/bin/env python3
# File: health.py
# Location: src/cli/
# Description: AIS-RTS health monitoring — lightweight metrics for pipeline
#              freshness, graph status, extraction timestamps, and error rates.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).parent.parent.parent
METRICS_PATH = PROJECT_ROOT / "data" / "tracking" / "pipeline_metrics.json"


def _load_metrics() -> Dict[str, Any]:
    """Load pipeline metrics, creating defaults if missing."""
    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    if METRICS_PATH.exists():
        with open(METRICS_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {
        "version": "1.0",
        "pipeline_runs": [],
        "errors": [],
        "last_updated": None,
    }


def _save_metrics(metrics: Dict[str, Any]) -> None:
    """Save pipeline metrics."""
    with open(METRICS_PATH, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)


def record_pipeline_run(status: str, duration_seconds: float, steps_completed: int = 0,
                        steps_failed: int = 0, notes: str = "") -> Dict[str, Any]:
    """Record a pipeline execution event.

    Args:
        status: "success", "partial_failure", or "failure"
        duration_seconds: Total pipeline duration
        steps_completed: Number of successful extractor steps
        steps_failed: Number of failed extractor steps
        notes: Optional notes about the run

    Returns:
        Updated metrics dictionary
    """
    metrics = _load_metrics()
    run = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "status": status,
        "duration_seconds": round(duration_seconds, 1),
        "steps_completed": steps_completed,
        "steps_failed": steps_failed,
        "notes": notes,
    }
    metrics["pipeline_runs"].append(run)
    # Keep last 100 runs
    if len(metrics["pipeline_runs"]) > 100:
        metrics["pipeline_runs"] = metrics["pipeline_runs"][-100:]
    metrics["last_updated"] = run["timestamp"]
    _save_metrics(metrics)
    return metrics


def record_error(error_type: str, message: str, phase: str = "unknown") -> None:
    """Record an error event."""
    metrics = _load_metrics()
    metrics["errors"].append({
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "error_type": error_type,
        "message": message[:500],
        "phase": phase,
    })
    if len(metrics["errors"]) > 200:
        metrics["errors"] = metrics["errors"][-200:]
    _save_metrics(metrics)


def get_health_status() -> Dict[str, Any]:
    """Get current health status with freshness checks.

    Returns a dict suitable for dashboard health cards or CLI status.
    """
    metrics = _load_metrics()
    graph_path = PROJECT_ROOT / "data" / "graph" / "ais_rts.kuzudb"
    extracted_path = PROJECT_ROOT / "data" / "extracted"
    manifest_path = extracted_path / "project_manifest.json"

    # Graph freshness
    graph_exists = graph_path.exists()
    graph_age_hours = None
    if graph_exists:
        graph_age_hours = (time.time() - graph_path.stat().st_mtime) / 3600

    # Extract freshness
    manifest_age_hours = None
    last_scan_timestamp = None
    if manifest_path.exists():
        manifest_age_hours = (time.time() - manifest_path.stat().st_mtime) / 3600
        try:
            with open(manifest_path, encoding="utf-8") as f:
                manifest = json.load(f)
            last_scan_timestamp = manifest.get("scan_timestamp")
        except Exception:
            pass

    # Recent runs
    runs = metrics.get("pipeline_runs", [])
    recent_runs = runs[-5:] if runs else []
    total_runs = len(runs)
    success_rate = 0.0
    if total_runs > 0:
        successes = sum(1 for r in runs if r["status"] == "success")
        success_rate = successes / total_runs

    # Error rate (last 24h)
    now = datetime.now(timezone.utc)
    errors_last_24h = sum(
        1 for e in metrics.get("errors", [])
        if (now - datetime.fromisoformat(e["timestamp"].replace("Z", "+00:00"))).total_seconds() < 86400
    )

    # Determine overall status
    if graph_exists and graph_age_hours and graph_age_hours < 24:
        graph_status = "fresh"
    elif graph_exists:
        graph_status = "stale"
    else:
        graph_status = "missing"

    if manifest_age_hours and manifest_age_hours < 24:
        extract_status = "fresh"
    elif manifest_path.exists():
        extract_status = "stale"
    else:
        extract_status = "missing"

    overall = "healthy"
    issues = []
    if graph_status == "missing":
        overall = "degraded"
        issues.append("Graph database not built")
    elif graph_status == "stale":
        issues.append(f"Graph database is {graph_age_hours:.0f}h old")
    if extract_status == "missing":
        overall = "degraded"
        issues.append("No extraction data found")
    elif extract_status == "stale":
        issues.append(f"Extraction data is {manifest_age_hours:.0f}h old")
    if errors_last_24h > 0:
        issues.append(f"{errors_last_24h} errors in last 24h")

    return {
        "status": overall,
        "graph_status": graph_status,
        "extract_status": extract_status,
        "graph_age_hours": round(graph_age_hours, 1) if graph_age_hours else None,
        "extract_age_hours": round(manifest_age_hours, 1) if manifest_age_hours else None,
        "last_scan_timestamp": last_scan_timestamp,
        "pipeline_runs_total": total_runs,
        "pipeline_success_rate": round(success_rate, 2),
        "errors_last_24h": errors_last_24h,
        "recent_runs": recent_runs,
        "issues": issues,
    }


def get_simple_metrics() -> Dict[str, Any]:
    """Get simplified health metrics for dashboard display."""
    status = get_health_status()

    # Count files in extracted directory
    extracted_path = PROJECT_ROOT / "data" / "extracted"
    file_count = sum(1 for _ in extracted_path.glob("*.json")) if extracted_path.exists() else 0

    return {
        "project": PROJECT_ROOT.name,
        "status": status["status"],
        "graph": "available" if status["graph_status"] != "missing" else "missing",
        "extraction": "available" if status["extract_status"] != "missing" else "missing",
        "last_scan": status["last_scan_timestamp"],
        "pipeline_runs": status["pipeline_runs_total"],
        "success_rate": status["pipeline_success_rate"],
        "extracted_files": file_count,
        "issues": status["issues"],
    }


def cmd_health(args):
    """Show AIS-RTS health status."""
    status = get_health_status()

    print("🏥 AIS-RTS Health Status")
    print("=" * 50)
    print(f"  Overall: {status['status'].upper()}")
    print(f"  Graph: {status['graph_status']} ({status['graph_age_hours']}h old)" if status['graph_age_hours']
          else f"  Graph: {status['graph_status']}")
    print(f"  Extraction: {status['extract_status']} ({status['extract_age_hours']}h old)" if status['extract_age_hours']
          else f"  Extraction: {status['extract_status']}")
    print(f"  Pipeline runs: {status['pipeline_runs_total']} (success rate: {status['pipeline_success_rate']:.0%})")
    print(f"  Errors (24h): {status['errors_last_24h']}")

    if status["issues"]:
        print(f"\n  Issues:")
        for issue in status["issues"]:
            print(f"    ⚠ {issue}")

    if status["recent_runs"]:
        print(f"\n  Recent Runs:")
        for run in status["recent_runs"][-5:]:
            icon = "✅" if run["status"] == "success" else "⚠️" if run["status"] == "partial_failure" else "❌"
            print(f"    {icon} {run['timestamp'][:19]}  {run['duration_seconds']}s  "
                  f"{run['steps_completed']}/{run['steps_completed'] + run['steps_failed']} steps")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="AIS-RTS Health Monitoring")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    if args.json:
        print(json.dumps(get_simple_metrics(), indent=2))
    else:
        cmd_health(args)