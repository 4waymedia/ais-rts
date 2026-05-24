#!/usr/bin/env python3
# File: init_project.py
# Location: src/cli/
# Description: Project initialization — creates .ais-rts/ workspace with config,
#              scan directories, graph storage, and .gitignore entries.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any


def init_project(project_root: str, project_name: str = "", force: bool = False) -> Dict[str, Any]:
    """Initialize an AIS-RTS project workspace.

    Creates .ais-rts/ directory structure with config, scan dirs, and
    recommended .gitignore entries. Never overwrites existing files unless
    --force is passed.

    Args:
        project_root: Path to the project directory
        project_name: Optional project name (defaults to directory name)
        force: Overwrite existing .ais-rts/ if present

    Returns:
        dict with status, created_paths, and warnings
    """
    root = Path(project_root).resolve()
    name = project_name or root.name
    ais_dir = root / ".ais-rts"

    result: Dict[str, Any] = {
        "status": "ok",
        "project_name": name,
        "project_root": str(root),
        "ais_rts_dir": str(ais_dir),
        "created_paths": [],
        "existing_paths": [],
        "warnings": [],
    }

    # Check if already initialized
    if ais_dir.exists() and not force:
        result["status"] = "already_initialized"
        result["warnings"].append(f"{ais_dir} already exists. Use --force to overwrite.")
        return result

    # Create directory structure
    subdirs = [
        ais_dir / "scans",
        ais_dir / "graph",
        ais_dir / "semantic",
        ais_dir / "extracted",
        ais_dir / "logs",
    ]

    for d in subdirs:
        d.mkdir(parents=True, exist_ok=True)
        result["created_paths"].append(str(d.relative_to(root)))

    # Create project config
    config_path = ais_dir / "project_config.json"
    config = {
        "project_name": name,
        "project_root": str(root),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "scan_version": "1.0.0",
        "last_scan": None,
        "scan_status": "not_scanned",
        "primary_language": "python",
        "included_paths": ["."],
        "excluded_paths": ["venv", ".venv", "node_modules", ".git", "__pycache__"],
    }

    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
    result["created_paths"].append(str(config_path.relative_to(root)))

    # Add .gitignore entries if .gitignore exists
    gitignore_path = root / ".gitignore"
    ais_entries = [
        "\n# AIS-RTS generated data (scan outputs, graph, semantic index)",
        ".ais-rts/scans/",
        ".ais-rts/graph/",
        ".ais-rts/semantic/",
        ".ais-rts/extracted/",
        ".ais-rts/logs/",
    ]

    if gitignore_path.exists():
        existing = gitignore_path.read_text(encoding="utf-8")
        if ".ais-rts/" not in existing:
            with open(gitignore_path, "a", encoding="utf-8") as f:
                f.write("\n".join(ais_entries) + "\n")
            result["warnings"].append("Added .ais-rts/ entries to .gitignore")
    else:
        with open(gitignore_path, "w", encoding="utf-8") as f:
            f.write("\n".join(ais_entries) + "\n")
        result["warnings"].append("Created .gitignore with .ais-rts/ entries")

    return result


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Initialize AIS-RTS project workspace")
    parser.add_argument("--project-root", "-p", type=str, default=".", help="Project root directory")
    parser.add_argument("--name", "-n", type=str, default="", help="Project name (default: directory name)")
    parser.add_argument("--force", "-f", action="store_true", help="Overwrite existing .ais-rts/")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()
    result = init_project(args.project_root, args.name, args.force)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        if result["status"] == "already_initialized":
            print(f"⚠ {result['warnings'][0]}")
            return

        print(f"✅ AIS-RTS project initialized: {result['project_name']}")
        print(f"   Directory: {result['ais_rts_dir']}")
        print(f"\n   Created:")
        for p in result["created_paths"]:
            print(f"     • {p}")
        if result["warnings"]:
            print(f"\n   Notes:")
            for w in result["warnings"]:
                print(f"     • {w}")
        print(f"\n   Next: ais-rts analyze")


if __name__ == "__main__":
    main()