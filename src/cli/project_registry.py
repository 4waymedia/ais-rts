#!/usr/bin/env python3
# File: project_registry.py
# Location: src/cli/
# Description: Multi-project registry — tracks all AIS-RTS-scanned projects
#              at ~/.ais-rts/projects.json with scan status and history.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


REGISTRY_DIR = Path.home() / ".ais-rts"
REGISTRY_PATH = REGISTRY_DIR / "projects.json"


def _load_registry() -> Dict[str, Any]:
    """Load the project registry, creating it if it doesn't exist."""
    REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    if REGISTRY_PATH.exists():
        with open(REGISTRY_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {"version": "1.0", "projects": {}}


def _save_registry(registry: Dict[str, Any]) -> None:
    """Save the project registry."""
    with open(REGISTRY_PATH, "w", encoding="utf-8") as f:
        json.dump(registry, f, indent=2)


def register_project(
    project_root: str,
    project_name: str,
    scan_status: str = "not_scanned",
) -> Dict[str, Any]:
    """Register a project in the global registry.

    Args:
        project_root: Absolute path to the project root
        project_name: Display name of the project
        scan_status: Current scan status

    Returns:
        dict with status and project entry
    """
    root = Path(project_root).resolve()
    registry = _load_registry()
    project_id = str(root)

    if project_id in registry["projects"]:
        # Update existing entry
        entry = registry["projects"][project_id]
        entry["last_accessed"] = datetime.now(timezone.utc).isoformat()
        entry["scan_status"] = scan_status
    else:
        entry = {
            "project_name": project_name,
            "project_root": str(root),
            "registered_at": datetime.now(timezone.utc).isoformat(),
            "last_accessed": datetime.now(timezone.utc).isoformat(),
            "last_scan": None,
            "scan_status": scan_status,
            "scan_count": 0,
        }
        registry["projects"][project_id] = entry

    _save_registry(registry)
    return {"status": "ok", "project": entry}


def list_projects() -> List[Dict[str, Any]]:
    """List all registered projects sorted by last accessed."""
    registry = _load_registry()
    projects = list(registry["projects"].values())
    projects.sort(key=lambda p: p.get("last_accessed", ""), reverse=True)
    return projects


def get_project(project_root: str) -> Optional[Dict[str, Any]]:
    """Get a specific project entry."""
    registry = _load_registry()
    project_id = str(Path(project_root).resolve())
    return registry["projects"].get(project_id)


def update_scan_status(
    project_root: str,
    scan_status: str,
    scan_time: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """Update scan status for a registered project."""
    registry = _load_registry()
    project_id = str(Path(project_root).resolve())

    if project_id not in registry["projects"]:
        return None

    entry = registry["projects"][project_id]
    entry["scan_status"] = scan_status
    entry["last_scan"] = scan_time or datetime.now(timezone.utc).isoformat()
    entry["last_accessed"] = datetime.now(timezone.utc).isoformat()
    if scan_status == "completed":
        entry["scan_count"] = entry.get("scan_count", 0) + 1

    _save_registry(registry)
    return entry


# ── CLI ────────────────────────────────────────────────────────────────────

def main():
    import argparse

    parser = argparse.ArgumentParser(description="AIS-RTS Project Registry")
    subparsers = parser.add_subparsers(dest="command")

    p_list = subparsers.add_parser("list", help="List all registered projects")
    p_list.set_defaults(func=cmd_list)

    p_register = subparsers.add_parser("register", help="Register a project")
    p_register.add_argument("--root", "-r", required=True, help="Project root path")
    p_register.add_argument("--name", "-n", help="Project name")
    p_register.set_defaults(func=cmd_register)

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        return
    args.func(args)


def cmd_list(args):
    projects = list_projects()
    if not projects:
        print("No projects registered. Run `ais-rts init` in a project directory.")
        return

    print(f"📋 Registered Projects ({len(projects)})")
    print("=" * 60)
    for p in projects:
        status_icon = {"completed": "✅", "scanning": "🔄", "not_scanned": "⬜", "failed": "❌"}.get(
            p.get("scan_status", ""), "⬜"
        )
        print(f"  {status_icon} {p['project_name']}")
        print(f"     Path: {p['project_root']}")
        print(f"     Status: {p.get('scan_status', 'unknown')}  "
              f"Scans: {p.get('scan_count', 0)}  "
              f"Last: {p.get('last_scan', 'never')}")
        print()


def cmd_register(args):
    root = args.root
    name = args.name or Path(root).resolve().name
    result = register_project(root, name)
    print(f"✅ Registered: {name} ({result['project']['project_root']})")


if __name__ == "__main__":
    main()