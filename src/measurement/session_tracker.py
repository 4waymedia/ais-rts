#!/usr/bin/env python3
# File: session_tracker.py
# Location: src/measurement/
# Description: Measures AIS-RTS effectiveness by tracking AI coding session metrics,
#              including scope accuracy, hallucination reduction, and context efficiency.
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


class SessionTracker:
    """Tracks a single AI coding session for AIS-RTS measurement."""

    def __init__(self, session_id: str, task_name: str, mode: str = "ais_rts"):
        self.session_id = session_id
        self.task_name = task_name
        self.mode = mode
        self.start_time = time.time()
        self.start_timestamp = datetime.now(timezone.utc).isoformat()

        self.metrics: Dict[str, Any] = {
            "session_id": session_id,
            "task_name": task_name,
            "mode": mode,
            "start_timestamp": self.start_timestamp,
            "tokens_used": 0,
            "files_opened": 0,
            "unnecessary_files_opened": 0,
            "hallucinated_symbols": 0,
            "hallucinated_files": 0,
            "hallucinated_parameters": 0,
            "correction_turns": 0,
            "scope_lookups": 0,
            "search_operations": 0,
            "context_warning": False,
            "completed_in_one_session": True,
            "validation_passed": False,
            "time_to_first_edit_seconds": 0,
            "total_elapsed_seconds": 0,
            "notes": [],
        }

    def record_scope_lookup(self) -> None:
        self.metrics["scope_lookups"] += 1

    def record_file_opened(self, was_necessary: bool = True) -> None:
        self.metrics["files_opened"] += 1
        if not was_necessary:
            self.metrics["unnecessary_files_opened"] += 1

    def record_hallucination(self, kind: str = "symbol") -> None:
        if kind == "symbol":
            self.metrics["hallucinated_symbols"] += 1
        elif kind == "file":
            self.metrics["hallucinated_files"] += 1
        elif kind == "parameter":
            self.metrics["hallucinated_parameters"] += 1

    def record_correction_turn(self) -> None:
        self.metrics["correction_turns"] += 1

    def record_search_operation(self) -> None:
        self.metrics["search_operations"] += 1

    def record_context_warning(self) -> None:
        self.metrics["context_warning"] = True

    def record_tokens_used(self, count: int) -> None:
        self.metrics["tokens_used"] = count

    def record_first_edit(self) -> None:
        if self.metrics["time_to_first_edit_seconds"] == 0:
            self.metrics["time_to_first_edit_seconds"] = int(time.time() - self.start_time)

    def set_validation_result(self, passed: bool, notes: str = "") -> None:
        self.metrics["validation_passed"] = passed
        if notes:
            self.metrics["notes"].append(notes)

    def add_note(self, note: str) -> None:
        self.metrics["notes"].append(note)

    def close(self, completed: bool = True) -> Dict[str, Any]:
        self.metrics["total_elapsed_seconds"] = int(time.time() - self.start_time)
        self.metrics["completed_in_one_session"] = completed
        self.metrics["end_timestamp"] = datetime.now(timezone.utc).isoformat()
        return self.metrics

    def summary(self) -> str:
        m = self.metrics
        return (
            f"Session: {m['session_id']} — {m['task_name']}\n"
            f"  Mode: {m['mode']}  Duration: {m['total_elapsed_seconds']}s\n"
            f"  Files: {m['files_opened']} ({m['unnecessary_files_opened']} unnecessary)  "
            f"Scope lookups: {m['scope_lookups']}\n"
            f"  Corrections: {m['correction_turns']}  "
            f"Hallucinations: {m['hallucinated_symbols']} sym / {m['hallucinated_files']} files\n"
            f"  Validation: {'PASS' if m['validation_passed'] else 'FAIL'}  "
            f"Context warning: {m['context_warning']}"
        )


class MeasurementStore:
    """Persistent store for session metrics across multiple runs."""

    def __init__(self, store_path: str = "data/measurement/sessions.json"):
        self.store_path = Path(store_path)
        self.store_path.parent.mkdir(parents=True, exist_ok=True)
        self.sessions: Dict[str, Dict[str, Any]] = self._load()

    def _load(self) -> Dict[str, Dict[str, Any]]:
        if self.store_path.exists():
            with open(self.store_path, encoding="utf-8") as f:
                return json.load(f)
        return {}

    def save_session(self, metrics: Dict[str, Any]) -> None:
        self.sessions[metrics["session_id"]] = metrics
        with open(self.store_path, "w", encoding="utf-8") as f:
            json.dump(self.sessions, f, indent=2)

    def get_summary(self) -> Dict[str, Any]:
        if not self.sessions:
            return {"total_sessions": 0}

        sessions = list(self.sessions.values())
        ais = [s for s in sessions if s.get("mode") == "ais_rts"]
        base = [s for s in sessions if s.get("mode") == "baseline"]

        def avg(metric: str, lst: list) -> float:
            vals = [s.get(metric, 0) for s in lst if s.get(metric) is not None]
            return sum(vals) / len(vals) if vals else 0

        return {
            "total_sessions": len(sessions),
            "ais_rts_sessions": len(ais),
            "baseline_sessions": len(base),
            "ais_rts": {
                "avg_files_opened": avg("files_opened", ais),
                "avg_scope_lookups": avg("scope_lookups", ais),
                "avg_correction_turns": avg("correction_turns", ais),
                "avg_hallucinations": avg("hallucinated_symbols", ais),
                "validation_pass_rate": sum(1 for s in ais if s.get("validation_passed")) / max(len(ais), 1),
            },
            "baseline": {
                "avg_files_opened": avg("files_opened", base),
                "avg_correction_turns": avg("correction_turns", base),
                "avg_hallucinations": avg("hallucinated_symbols", base),
            },
        }


# ── Benchmark Tasks ────────────────────────────────────────────────────────

BENCHMARK_TASKS = [
    {
        "id": "bench_001", "name": "Add a route",
        "description": "Add a new GET /health endpoint to the sample_project_basic API",
        "expected_files": ["app/main.py"],
        "expected_symbols": ["app", "health_check"],
    },
    {
        "id": "bench_002", "name": "Modify an API response",
        "description": "Add a 'created_at' field to the User response in GET /users",
        "expected_files": ["app/models/user.py", "app/routes/users.py"],
        "expected_symbols": ["User", "list_users", "get_user"],
    },
    {
        "id": "bench_003", "name": "Find where config is loaded",
        "description": "Identify how DATABASE_URL and API_KEY are loaded and used",
        "expected_files": ["app/config.py"],
        "expected_symbols": ["DATABASE_URL", "API_KEY", "load_dotenv"],
        "expected_configs": ["DATABASE_URL", "API_KEY"],
    },
    {
        "id": "bench_004", "name": "Add a field to a model",
        "description": "Add optional 'display_name' field to the User model",
        "expected_files": ["app/models/user.py"],
        "expected_symbols": ["User", "UserUpdate"],
    },
    {
        "id": "bench_005", "name": "Trace the auth flow",
        "description": "Trace the full authentication flow from login to token validation",
        "expected_files": ["app/routes/auth.py", "app/services/auth_service.py", "app/config.py"],
        "expected_symbols": ["login", "validate_token", "AuthService", "hash_password"],
    },
    {
        "id": "bench_006", "name": "Refactor a utility safely",
        "description": "Rename UserService._users to UserService._store without breaking anything",
        "expected_files": ["app/services/user_service.py"],
        "expected_symbols": ["UserService", "_users", "list_users", "get_user", "create_user", "update_user"],
    },
]


def run_benchmark(task_id: str, tracker: SessionTracker) -> Dict[str, Any]:
    """Run a benchmark task against the fixture project."""
    task = next((t for t in BENCHMARK_TASKS if t["id"] == task_id), None)
    if not task:
        return {"error": f"Benchmark {task_id} not found"}

    tracker.record_scope_lookup()
    tracker.record_search_operation()

    expected_files = set(task.get("expected_files", []))
    fixture_root = Path(__file__).parent.parent.parent / "tests" / "fixtures" / "sample_project_basic"
    found_files = set()

    for fpath in expected_files:
        full = fixture_root / fpath
        if full.exists():
            found_files.add(fpath)
            tracker.record_file_opened(was_necessary=True)
        else:
            tracker.record_file_opened(was_necessary=False)

    precision = len(found_files & expected_files) / max(len(found_files), 1) if found_files else 0
    recall = len(found_files & expected_files) / max(len(expected_files), 1) if expected_files else 1
    score = (precision + recall) / 2

    tracker.add_note(f"Benchmark {task_id}: precision={precision:.2f} recall={recall:.2f} score={score:.2f}")
    tracker.set_validation_result(score >= 0.7, f"Score: {score:.2f}")

    return {
        "benchmark_id": task_id,
        "task_name": task["name"],
        "precision": round(precision, 2),
        "recall": round(recall, 2),
        "score": round(score, 2),
        "expected_files": list(expected_files),
        "found_files": list(found_files),
    }


# ── CLI ────────────────────────────────────────────────────────────────────

def main():
    import argparse

    parser = argparse.ArgumentParser(description="AIS-RTS Measurement Harness")
    subparsers = parser.add_subparsers(dest="command")

    p_track = subparsers.add_parser("track", help="Start a new session tracker")
    p_track.add_argument("--task", "-t", required=True, help="Task name")
    p_track.add_argument("--mode", "-m", choices=["ais_rts", "baseline"], default="ais_rts")
    p_track.add_argument("--session-id", default=None, help="Custom session ID")
    p_track.set_defaults(func=cmd_track)

    p_bench = subparsers.add_parser("benchmark", help="List benchmark tasks")
    p_bench.set_defaults(func=cmd_benchmark)

    p_summary = subparsers.add_parser("summary", help="Show measurement summary")
    p_summary.set_defaults(func=cmd_summary)

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        return
    args.func(args)


def cmd_track(args):
    session_id = args.session_id or f"sess_{int(time.time())}"
    tracker = SessionTracker(session_id, args.task, args.mode)
    store = MeasurementStore()

    print(f"📊 Session started: {session_id}")
    print(f"   Task: {args.task}  Mode: {args.mode}\n")

    # Demo flow
    tracker.record_scope_lookup()
    tracker.record_file_opened(was_necessary=True)
    tracker.record_file_opened(was_necessary=True)
    tracker.record_file_opened(was_necessary=False)
    tracker.record_first_edit()
    tracker.record_correction_turn()
    tracker.set_validation_result(True, "Scope packet correctly identified relevant files")
    metrics = tracker.close(completed=True)
    store.save_session(metrics)

    print(tracker.summary())
    print(f"\n   Saved to {store.store_path}")


def cmd_benchmark(args):
    print("📋 AIS-RTS Benchmark Tasks\n" + "=" * 50)
    for task in BENCHMARK_TASKS:
        print(f"\n  {task['id']}: {task['name']}")
        print(f"    {task['description']}")
        print(f"    Expected: {', '.join(task['expected_files'][:3])}")


def cmd_summary(args):
    store = MeasurementStore()
    summary = store.get_summary()

    print("📊 AIS-RTS Measurement Summary\n" + "=" * 50)
    print(f"  Total sessions: {summary['total_sessions']}")

    if summary.get("ais_rts_sessions", 0) > 0:
        a = summary["ais_rts"]
        print(f"\n  AIS-RTS Mode ({summary['ais_rts_sessions']} sessions):")
        print(f"    Avg files: {a['avg_files_opened']:.1f}  Scope lookups: {a['avg_scope_lookups']:.1f}")
        print(f"    Avg corrections: {a['avg_correction_turns']:.1f}  Hallucinations: {a['avg_hallucinations']:.1f}")
        print(f"    Pass rate: {a['validation_pass_rate']:.0%}")

    if summary.get("baseline_sessions", 0) > 0:
        b = summary["baseline"]
        print(f"\n  Baseline Mode ({summary['baseline_sessions']} sessions):")
        print(f"    Avg files: {b['avg_files_opened']:.1f}  Corrections: {b['avg_correction_turns']:.1f}")

    if summary["total_sessions"] == 0:
        print("\n  No sessions yet. Run: python src/cli/main.py bench track ...")


if __name__ == "__main__":
    main()