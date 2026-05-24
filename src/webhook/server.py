#!/usr/bin/env python3
# File: server.py
# Location: src/webhook/
# Description: Git webhook HTTP server — listens for push/commit events and
#              triggers incremental AIS-RTS re-extraction automatically.
#              Supports GitHub, GitLab, and Bitbucket webhook payloads.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import hashlib
import hmac
import json
import logging
import os
import subprocess
import sys
import time
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional

# ── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("ais-rts-webhook")

# ── Configuration ───────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_ROOT = PROJECT_ROOT / "data"
EXTRACTED_DIR = DATA_ROOT / "extracted"
GRAPH_DB = DATA_ROOT / "graph" / "ais_rts.kuzudb"
WEBHOOK_LOG = DATA_ROOT / "tracking" / "webhook_events.json"

# Defaults: bind locally by default for safety
DEFAULT_BIND = "127.0.0.1"
DEFAULT_PORT = 8099
WEBHOOK_SECRET = os.environ.get("AIS_RTS_WEBHOOK_SECRET", "")

# ── Provider detection ─────────────────────────────────────────────────────

# File extensions that should trigger extraction (not just .py)
RELEVANT_EXTENSIONS = frozenset({
    ".py", ".pyx", ".pxd",        # Python source
    ".toml", ".cfg", ".ini",      # Config
    ".yaml", ".yml",              # Config / CI
    ".json",                      # Schemas, manifests, package.json
    ".env", ".env.example",       # Environment
    ".txt",                       # requirements.txt, constraints.txt
    ".lock",                      # poetry.lock, Pipfile.lock
})

RELEVANT_FILENAMES = frozenset({
    "requirements.txt",
    "requirements-dev.txt",
    "constraints.txt",
    "pyproject.toml",
    "setup.py",
    "setup.cfg",
    "Dockerfile",
    "docker-compose.yml",
    "docker-compose.yaml",
    "Makefile",
    "Pipfile",
    ".gitignore",
})


def is_relevant_project_file(path: str) -> bool:
    """Check if a file change warrants re-extraction."""
    name = os.path.basename(path)
    if name in RELEVANT_FILENAMES:
        return True
    _, ext = os.path.splitext(path)
    if ext.lower() in RELEVANT_EXTENSIONS:
        return True
    # Special: .env.* files
    if ".env" in name:
        return True
    return False


def detect_provider(headers) -> str:
    """Detect which git provider sent the webhook."""
    if headers.get("X-GitHub-Event"):
        return "github"
    if headers.get("X-Gitlab-Event"):
        return "gitlab"
    if headers.get("X-Event-Key"):
        return "bitbucket"
    return "unknown"


# ── Signature / token verification (per-provider) ──────────────────────────

def verify_github_hmac(body: bytes, signature_header: str) -> bool:
    """Verify GitHub webhook signature: sha256=<hex>"""
    if not WEBHOOK_SECRET or not signature_header:
        return bool(WEBHOOK_SECRET) == bool(signature_header)  # both must be set or both absent
    if not signature_header.startswith("sha256="):
        return False
    sig = signature_header[7:]
    expected = hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


def verify_gitlab_token(token: str) -> bool:
    """Verify GitLab webhook: simple token comparison."""
    if not WEBHOOK_SECRET or not token:
        return bool(WEBHOOK_SECRET) == bool(token)
    return hmac.compare_digest(WEBHOOK_SECRET, token)


def verify_bitbucket_signature(body: bytes, signature_header: str) -> bool:
    """Verify Bitbucket webhook signature: sha256=<hex> (same as GitHub)."""
    return verify_github_hmac(body, signature_header)


def verify_manual_auth(request_path: str, body_bytes: bytes, headers) -> bool:
    """Verify authorization for manual /trigger endpoint.

    Accepts Authorization: Bearer <secret> header.
    """
    if not WEBHOOK_SECRET:
        return False  # /trigger requires a secret
    auth = headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        token = auth[7:].strip()
        return hmac.compare_digest(WEBHOOK_SECRET, token)
    # Fallback: check query param
    import urllib.parse
    parsed = urllib.parse.urlparse(request_path)
    params = urllib.parse.parse_qs(parsed.query)
    token = params.get("token", [None])[0]
    if token:
        return hmac.compare_digest(WEBHOOK_SECRET, token)
    return False


# ── Payload parsers (per-provider) ─────────────────────────────────────────

def extract_changed_files_github(payload: Dict[str, Any]) -> List[str]:
    """Extract changed file paths from a GitHub push payload."""
    files: List[str] = []
    commits = payload.get("commits", [])
    for commit in commits:
        files.extend(commit.get("added", []))
        files.extend(commit.get("modified", []))
        files.extend(commit.get("removed", []))
    return list(set(files))


def extract_changed_files_gitlab(payload: Dict[str, Any]) -> List[str]:
    """Extract changed file paths from a GitLab push payload."""
    files: List[str] = []
    commits = payload.get("commits", [])
    for commit in commits:
        files.extend(commit.get("added", []))
        files.extend(commit.get("modified", []))
        files.extend(commit.get("removed", []))
    return list(set(files))


def extract_changed_files_bitbucket(payload: Dict[str, Any]) -> List[str]:
    """Extract changed file paths from a Bitbucket push payload."""
    files: List[str] = []
    changes = payload.get("push", {}).get("changes", [])
    for change in changes:
        if change.get("old"):
            files.append(change["old"].get("name", ""))
        if change.get("new"):
            files.append(change["new"].get("name", ""))
    return [f for f in files if f]


def extract_changed_files(payload: Dict[str, Any], provider: str) -> List[str]:
    """Extract changed file paths based on detected provider."""
    if provider == "github":
        return extract_changed_files_github(payload)
    elif provider == "gitlab":
        return extract_changed_files_gitlab(payload)
    elif provider == "bitbucket":
        return extract_changed_files_bitbucket(payload)
    else:
        # Unknown — try generic extraction
        return extract_changed_files_github(payload) or extract_changed_files_gitlab(payload)


def extract_payload_summary(payload: Dict[str, Any], provider: str) -> Dict[str, Any]:
    """Extract a lightweight summary from the payload for logging."""
    if provider == "github":
        return {
            "repo": payload.get("repository", {}).get("full_name", "unknown"),
            "ref": payload.get("ref", ""),
            "commits": len(payload.get("commits", [])),
            "pusher": payload.get("pusher", {}).get("name", ""),
        }
    elif provider == "gitlab":
        return {
            "repo": payload.get("project", {}).get("path_with_namespace", "unknown"),
            "ref": payload.get("ref", ""),
            "commits": len(payload.get("commits", [])),
            "pusher": payload.get("user_username", ""),
        }
    elif provider == "bitbucket":
        return {
            "repo": payload.get("repository", {}).get("full_name", "unknown"),
            "ref": "",
            "commits": 0,
            "pusher": payload.get("actor", {}).get("username", ""),
        }
    return {"repo": "unknown"}


# ── Pipeline runner ─────────────────────────────────────────────────────────

def run_pipeline(data_root: str = "data", incremental: bool = True) -> Dict[str, Any]:
    """Run the AIS-RTS extraction pipeline synchronously. Returns status dict."""
    script = PROJECT_ROOT / "scripts" / "run_all_extractors.py"
    cmd = [sys.executable, str(script), "--data-root", data_root]
    if incremental:
        cmd.append("--incremental")

    start_time = time.time()
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300, cwd=str(PROJECT_ROOT))
        elapsed = round(time.time() - start_time, 1)
        return {
            "success": result.returncode == 0,
            "exit_code": result.returncode,
            "duration_seconds": elapsed,
            "stdout": result.stdout[-2000:],  # last 2000 chars
            "stderr": result.stderr[-1000:] if result.stderr else "",
            "incremental": incremental,
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "exit_code": -1,
            "duration_seconds": 300,
            "stdout": "",
            "stderr": "Pipeline timed out after 300s",
            "incremental": incremental,
        }
    except FileNotFoundError:
        return {
            "success": False,
            "exit_code": -1,
            "duration_seconds": 0,
            "stdout": "",
            "stderr": "Pipeline script not found",
            "incremental": incremental,
        }


def update_snapshot() -> bool:
    """Update the incremental snapshot after a successful pipeline run."""
    try:
        from src.extractors.incremental_extractor import IncrementalExtractor
        extractor = IncrementalExtractor(str(DATA_ROOT))
        extractor.update_snapshot(str(PROJECT_ROOT))
        return True
    except (ImportError, OSError) as e:
        logger.error(f"Failed to update snapshot: {e}")
        return False


# ── Event logging ──────────────────────────────────────────────────────────

def log_webhook_event(event: Dict[str, Any]) -> None:
    """Log a webhook event to persistent storage (thread-safe)."""
    WEBHOOK_LOG.parent.mkdir(parents=True, exist_ok=True)

    with _events_lock:
        events: list = []
        if WEBHOOK_LOG.exists():
            try:
                with open(WEBHOOK_LOG, encoding="utf-8") as f:
                    events = json.load(f)
            except (OSError, json.JSONDecodeError):
                events = []

        events.append(event)
        # Keep last 200 events
        if len(events) > 200:
            events = events[-200:]

        with open(WEBHOOK_LOG, "w", encoding="utf-8") as f:
            json.dump(events, f, indent=2)


_events_lock = threading.Lock()

# ── Pipeline concurrency (properly locked) ─────────────────────────────────

_pipeline_lock = threading.Lock()
_pipeline_running = False


def trigger_pipeline_async(incremental: bool = True) -> Dict[str, Any]:
    """Trigger pipeline in background, return immediate acknowledgement.

    Uses the lock to prevent race conditions between concurrent requests.
    """
    global _pipeline_running

    with _pipeline_lock:
        if _pipeline_running:
            return {"status": "skipped", "reason": "pipeline already running"}
        _pipeline_running = True

    def _run():
        global _pipeline_running
        logger.info(f"Starting pipeline (incremental={incremental})")
        result = run_pipeline(str(DATA_ROOT), incremental=incremental)
        if result["success"]:
            update_snapshot()
        logger.info(f"Pipeline complete: success={result['success']}, duration={result['duration_seconds']}s")

        with _pipeline_lock:
            _pipeline_running = False

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()
    return {"status": "accepted", "incremental": incremental}


# ── HTTP Request Handler ────────────────────────────────────────────────────

class WebhookHandler(BaseHTTPRequestHandler):
    """HTTP handler for git webhook events."""

    def log_message(self, format, *args):
        """Suppress default HTTP logging — use our own logger."""
        logger.info(f"{self.client_address[0]} - {format % args}")

    def _send_json(self, status_code: int, data: Dict[str, Any]) -> None:
        """Send a JSON response."""
        body = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        """Handle GET requests."""
        if self.path == "/" or self.path == "/health":
            self._send_json(200, {
                "service": "AIS-RTS Webhook Server",
                "version": "1.0",
                "status": "running",
                "pipeline_running": _pipeline_running,
                "data_root": str(DATA_ROOT),
                "graph_exists": GRAPH_DB.exists(),
                "secret_configured": bool(WEBHOOK_SECRET),
                "timestamp": datetime.now(timezone.utc).isoformat(),
            })
        elif self.path == "/events":
            # Return recent webhook events
            events: list = []
            if WEBHOOK_LOG.exists():
                try:
                    with open(WEBHOOK_LOG, encoding="utf-8") as f:
                        events = json.load(f)
                except (OSError, json.JSONDecodeError):
                    pass
            self._send_json(200, {"events": events[-20:]})
        else:
            self._send_json(404, {"error": "not found"})

    def do_POST(self):
        """Handle POST requests (webhook payloads)."""
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length) if content_length else b""

        # Detect provider and verify accordingly
        provider = detect_provider(self.headers)

        if provider == "github":
            sig = self.headers.get("X-Hub-Signature-256", "")
            if not verify_github_hmac(body, sig):
                self._send_json(403, {"error": "invalid github signature"})
                return
        elif provider == "gitlab":
            token = self.headers.get("X-Gitlab-Token", "")
            if not verify_gitlab_token(token):
                self._send_json(403, {"error": "invalid gitlab token"})
                return
        elif provider == "bitbucket":
            sig = self.headers.get("X-Hub-Signature", "")
            if not verify_bitbucket_signature(body, sig):
                self._send_json(403, {"error": "invalid bitbucket signature"})
                return

        # Parse payload
        payload: Dict[str, Any] = {}
        if body:
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid JSON payload"})
                return

        # ── Route by path ─────────────────────────────────────────────────
        if self.path in ("/webhook", "/github", "/gitlab", "/bitbucket"):
            # Auto-detect: extract changed files and decide whether to trigger
            changed_files = extract_changed_files(payload, provider)
            relevant = [f for f in changed_files if is_relevant_project_file(f)]
            should_trigger = len(relevant) > 0

            event: Dict[str, Any] = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event_type": self.headers.get("X-GitHub-Event",
                               self.headers.get("X-Gitlab-Event",
                               self.headers.get("X-Event-Key", "unknown"))),
                "provider": provider,
                "path": self.path,
                "triggered": should_trigger,
                "changed_files_total": len(changed_files),
                "relevant_files_total": len(relevant),
                "relevant_files": relevant[:20],
                "payload_summary": extract_payload_summary(payload, provider),
            }

            if should_trigger:
                result = trigger_pipeline_async(incremental=True)
                event["pipeline"] = result

            # Log AFTER pipeline decision (so result is included)
            log_webhook_event(event)

            if should_trigger:
                self._send_json(202, {"message": "pipeline triggered", "pipeline": event.get("pipeline"), "event": event})
            else:
                self._send_json(200, {
                    "message": "no relevant project file changes detected, skipped",
                    "changed_files": relevant[:10],
                    "event": event,
                })

        elif self.path in ("/trigger", "/trigger/"):
            # Manual trigger — requires auth if secret is configured
            if not verify_manual_auth(self.path, body, self.headers):
                self._send_json(401, {"error": "unauthorized — provide Bearer token or ?token= query param"})
                return

            incremental = payload.get("incremental", True)
            result = trigger_pipeline_async(incremental=incremental)
            event = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "event_type": "manual",
                "provider": "manual",
                "path": self.path,
                "triggered": True,
                "payload_summary": {"incremental": incremental},
                "pipeline": result,
            }
            log_webhook_event(event)
            self._send_json(202, {"message": "pipeline triggered", "result": result})

        else:
            self._send_json(404, {"error": "unknown endpoint"})


# ── Server lifecycle ────────────────────────────────────────────────────────

def run_server(port: int = DEFAULT_PORT, bind: str = DEFAULT_BIND) -> None:
    """Start the webhook HTTP server (blocking)."""
    # Safety warning for public binding
    if bind in ("0.0.0.0", "::", "") and not WEBHOOK_SECRET:
        logger.warning("")
        logger.warning("  ⚠ SECURITY WARNING: Binding to 0.0.0.0 without AIS_RTS_WEBHOOK_SECRET set!")
        logger.warning("  The webhook server is accessible from ANY network interface.")
        logger.warning("  Set AIS_RTS_WEBHOOK_SECRET for HMAC/token verification, or")
        logger.warning("  use --bind 127.0.0.1 for local-only access.")
        logger.warning("")

    server = HTTPServer((bind, port), WebhookHandler)
    logger.info(f"AIS-RTS Webhook Server starting on {bind}:{port}")
    logger.info(f"  Health check: http://localhost:{port}/health")
    logger.info(f"  Webhook URL:  http://localhost:{port}/webhook")
    logger.info(f"  Manual trigger: POST http://localhost:{port}/trigger")
    logger.info(f"  Events log:   GET  http://localhost:{port}/events")
    if WEBHOOK_SECRET:
        logger.info("  HMAC/token verification: ENABLED")
        logger.info("  GitHub:    X-Hub-Signature-256: sha256=<hex>")
        logger.info("  GitLab:    X-Gitlab-Token: <secret>")
        logger.info("  Manual:    Authorization: Bearer <secret>")
    else:
        logger.info("  HMAC/token verification: DISABLED (set AIS_RTS_WEBHOOK_SECRET to enable)")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down...")
        server.shutdown()


# ── CLI ─────────────────────────────────────────────────────────────────────

def main():
    import argparse

    parser = argparse.ArgumentParser(description="AIS-RTS Git Webhook Server")
    parser.add_argument("--port", "-p", type=int, default=DEFAULT_PORT,
                        help=f"Port to listen on (default: {DEFAULT_PORT})")
    parser.add_argument("--bind", "-b", default=DEFAULT_BIND,
                        help=f"Address to bind (default: {DEFAULT_BIND})")
    parser.add_argument("--trigger", action="store_true",
                        help="Trigger a pipeline run synchronously and exit")
    parser.add_argument("--full", action="store_true",
                        help="Run a full (non-incremental) pipeline with --trigger")
    args = parser.parse_args()

    if args.trigger:
        # CLI mode: run synchronously so the process waits for completion
        incremental = not args.full
        logger.info(f"Triggering pipeline synchronously (incremental={incremental})...")
        result = run_pipeline(str(DATA_ROOT), incremental=incremental)
        if result["success"]:
            update_snapshot()
            logger.info("Snapshot updated after successful run.")
        print(json.dumps(result, indent=2))
        return

    run_server(args.port, args.bind)


if __name__ == "__main__":
    main()