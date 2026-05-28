#!/usr/bin/env python3
"""Automatic alert system for AIS-RTS pipeline failures via webhooks (Slack/Discord).

Env vars:
  AIS_RTS_ALERT_WEBHOOK_URL  — Slack/Discord webhook URL
  AIS_RTS_ALERT_ON_FAILURE   — "0" to disable failure alerts (default: 1)
  AIS_RTS_ALERT_ON_STALE     — "0" to disable stale-graph alerts (default: 1)

Usage:
  python -m src.cli.alerts check  — one-shot health check + alert if needed
  python -m src.cli.alerts test   — send a test alert
"""

import json, os, sys, time, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

PROJECT_ROOT = Path(__file__).parent.parent.parent
WEBHOOK_URL = os.environ.get("AIS_RTS_ALERT_WEBHOOK_URL", "")
ALERT_ON_FAILURE = os.environ.get("AIS_RTS_ALERT_ON_FAILURE", "1") == "1"
ALERT_ON_STALE = os.environ.get("AIS_RTS_ALERT_ON_STALE", "1") == "1"
STATE_FILE = PROJECT_ROOT / "data" / "tracking" / "alert_state.json"


def _load_state():
    if STATE_FILE.exists():
        try:
            with open(STATE_FILE, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            pass
    return {"last_alerted": {}, "alert_history": []}


def _save_state(state):
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def _should_alert(key, cooldown_min=60):
    s = _load_state()
    now = time.time()
    if now - s["last_alerted"].get(key, 0) < cooldown_min * 60:
        return False
    s["last_alerted"][key] = now
    _save_state(s)
    return True


def _send_webhook(title, message, color="#FF0000"):
    if not WEBHOOK_URL:
        print("[ALERT] No AIS_RTS_ALERT_WEBHOOK_URL configured.")
        return False
    payload = {"attachments": [{"color": color, "title": title, "text": message, "footer": "AIS-RTS", "ts": int(time.time())}]}
    try:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(WEBHOOK_URL, data=data, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            return 200 <= resp.status < 300
    except Exception as e:
        print(f"[ALERT] Send failed: {e}")
        return False


def _log_alert(atype, msg):
    s = _load_state()
    s["alert_history"].append({"timestamp": datetime.now(timezone.utc).isoformat(), "type": atype, "message": msg})
    if len(s["alert_history"]) > 50:
        s["alert_history"] = s["alert_history"][-50:]
    _save_state(s)


def check_and_alert():
    from src.cli.health import get_health_status
    status = get_health_status()
    triggered = False

    if ALERT_ON_FAILURE:
        for run in status.get("recent_runs", [])[-3:]:
            if run.get("status") == "failure":
                if _should_alert(f"fail_{run.get('timestamp','')}", 120):
                    _send_webhook("Pipeline Failed", f"Run at {run.get('timestamp','?')} failed.\nRun `ais-rts analyze` to retry.")
                    triggered = True
                break

    if ALERT_ON_STALE and status.get("graph_status") == "stale" and status.get("graph_age_hours", 0) > 24:
        if _should_alert("stale", 360):
            _send_webhook("Graph Stale", f"Graph is {status['graph_age_hours']:.0f}h old. Run `ais-rts project`.", "#FFA500")
            triggered = True

    if triggered:
        _log_alert("check", f"alerts triggered: status={status.get('status')}")
    return triggered


def cmd_check(args):
    if check_and_alert():
        print("Alerts triggered and sent.")
    else:
        print("No alerts needed.")


def cmd_test(args):
    print("Sending test alert...")
    if _send_webhook("AIS-RTS Test", "Test alert — webhook configured correctly.", "#36A64F"):
        print("Sent successfully.")
        _log_alert("test", "test alert")
    else:
        print("Failed. Check AIS_RTS_ALERT_WEBHOOK_URL.")


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser()
    s = p.add_subparsers(dest="cmd")
    s.add_parser("check").set_defaults(func=cmd_check)
    s.add_parser("test").set_defaults(func=cmd_test)
    a = p.parse_args()
    if not hasattr(a, "func"): p.print_help(); sys.exit(1)
    a.func(a)