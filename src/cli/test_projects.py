#!/usr/bin/env python3
# File: test_projects.py
# Location: src/cli/
# Description: GitHub repo test project management — clone real repos as
#              AIS-RTS test fixtures, scan them, and register in the
#              multi-project dashboard. Lets users test AIS-RTS against
#              real-world codebases (FastAPI, Django, Flask, their own repo).
#
# Usage:
#   ais-rts test-projects add <github-url>        # Clone, scan, register
#   ais-rts test-projects list                     # List all test projects
#   ais-rts test-projects remove <project-name>     # Remove a project
#   ais-rts test-projects update <project-name>    # Re-pull + re-scan
#   ais-rts test-projects update-all               # Update all projects
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).parent.parent.parent
TESTS_DIR = PROJECT_ROOT / "tests" / "fixtures"


def _parse_repo_url(url: str) -> Dict[str, str]:
    """Parse a GitHub URL into owner, repo, and clone URL.

    Accepts: https://github.com/owner/repo, https://github.com/owner/repo.git,
             git@github.com:owner/repo.git, owner/repo
    """
    url = url.strip().rstrip("/")

    # Handle owner/repo shorthand
    if "/" in url and not url.startswith("http") and not url.startswith("git@"):
        owner, repo = url.split("/")[:2]
        repo = repo.replace(".git", "")
        return {
            "owner": owner,
            "repo": repo,
            "clone_url": f"https://github.com/{owner}/{repo}.git",
            "full_name": f"{owner}/{repo}",
        }

    # Handle full URLs
    parsed = urlparse(url)
    path = parsed.path.rstrip("/").replace(".git", "")
    parts = path.strip("/").split("/")
    if len(parts) >= 2:
        owner, repo = parts[-2], parts[-1]
        clone_url = url if url.endswith(".git") else f"{url.rstrip('/')}.git"
        if url.startswith("git@"):
            clone_url = url
        return {
            "owner": owner,
            "repo": repo,
            "clone_url": clone_url,
            "full_name": f"{owner}/{repo}",
        }

    raise ValueError(f"Could not parse repo from URL: {url}")


def _run_git(args: List[str], cwd: Path) -> subprocess.CompletedProcess:
    """Run a git command, returns CompletedProcess."""
    return subprocess.run(
        ["git"] + args,
        capture_output=True, text=True, timeout=60, cwd=str(cwd),
    )


def _run_cli(args: List[str], cwd: Path = None) -> subprocess.CompletedProcess:
    """Run the AIS-RTS CLI from the given working directory."""
    return subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "src" / "cli" / "main.py")] + args,
        capture_output=True, text=True, timeout=300, cwd=str(cwd or PROJECT_ROOT),
    )


def cmd_add(args) -> None:
    """Clone a GitHub repo, scan it, and register as a test project."""
    repo_info = _parse_repo_url(args.url)
    project_name = args.name or repo_info["repo"]
    target_dir = TESTS_DIR / project_name

    # 1. Clone (or skip if exists)
    if target_dir.exists():
        print(f"  📁 {project_name} already exists at {target_dir}")
        # Pull latest if requested
        if not args.skip_pull:
            print(f"  🔄 Pulling latest...")
            result = _run_git(["pull", "--ff-only"], target_dir)
            if result.returncode != 0:
                print(f"  ⚠ Pull failed: {result.stderr[:200]}")
    else:
        print(f"  📥 Cloning {repo_info['full_name']}...")
        clone_args = ["clone"]
        if args.depth:
            clone_args.extend(["--depth", str(args.depth)])
        if args.branch:
            clone_args.extend(["--branch", args.branch])
        clone_args.extend([repo_info["clone_url"], str(target_dir)])

        result = _run_git(clone_args, PROJECT_ROOT)
        if result.returncode != 0:
            # Retry without --depth on failure
            print(f"  ⚠ Shallow clone failed, retrying full clone...")
            clone_args = [a for a in clone_args if a not in ("--depth", str(args.depth))]
            result = _run_git(clone_args, PROJECT_ROOT)
            if result.returncode != 0:
                print(f"  ❌ Clone failed: {result.stderr[:300]}")
                # Clean up partial clone
                if target_dir.exists():
                    import shutil
                    shutil.rmtree(target_dir, ignore_errors=True)
                sys.exit(1)

    # 2. Warn for large repos
    py_count = len(list(target_dir.rglob("*.py")))
    if py_count > 500:
        print(f"  ⚠ Large repo detected: {py_count} Python files. Scan may take a while.")

    # 3. Register in global registry
    print(f"  📋 Registering {project_name}...")
    from src.cli.project_registry import register_project
    entry = register_project(
        str(target_dir),
        project_name,
        scan_status="scanning",
    )

    # 4. Run extraction pipeline (skip if --skip-scan)
    if not args.skip_scan:
        print(f"  🔬 Scanning {project_name} ({py_count} Python files)...")
        scan_result = _run_cli(
            ["analyze", "--data-root", str(target_dir / "data")],
            cwd=target_dir,
        )
        if scan_result.returncode == 0:
            print(f"  ✅ Extraction complete")

            # Build Kùzu graph
            print(f"  🧠 Building graph...")
            proj_result = _run_cli(
                ["project", "--data-root", str(target_dir / "data")],
                cwd=target_dir,
            )
            if proj_result.returncode == 0:
                print(f"  ✅ Graph built")

                # Update scan status
                from src.cli.project_registry import update_scan_status
                update_scan_status(str(target_dir), "completed")
            else:
                print(f"  ⚠ Graph build failed")
                from src.cli.project_registry import update_scan_status
                update_scan_status(str(target_dir), "failed")
        else:
            print(f"  ⚠ Extraction failed (exit {scan_result.returncode})")
            if scan_result.stderr:
                print(f"     {scan_result.stderr[:300]}")
            from src.cli.project_registry import update_scan_status
            update_scan_status(str(target_dir), "failed")
    else:
        from src.cli.project_registry import update_scan_status
        update_scan_status(str(target_dir), "not_scanned")

    # 5. Add GitHub metadata to registry
    _add_github_metadata(str(target_dir), repo_info)

    print(f"\n  ✅ {project_name} ready")
    print(f"     Path: {target_dir}")
    print(f"     Py files: {py_count}")
    print(f"     Open dashboard: ais-rts dashboard")


def _add_github_metadata(project_root: str, repo_info: Dict[str, str]) -> None:
    """Add GitHub-specific metadata to the project registry entry."""
    from src.cli.project_registry import _load_registry, _save_registry, REGISTRY_PATH

    registry = _load_registry()
    project_id = str(Path(project_root).resolve())

    if project_id in registry["projects"]:
        entry = registry["projects"][project_id]
        entry["source_url"] = f"https://github.com/{repo_info['full_name']}"
        entry["source_type"] = "github"
        entry["repo_full_name"] = repo_info["full_name"]
        entry["repo_owner"] = repo_info["owner"]
        entry["clone_url"] = repo_info["clone_url"]
        entry["added_at"] = entry.get("added_at") or datetime.now(timezone.utc).isoformat()

        # Get current HEAD commit SHA
        target_dir = Path(project_root)
        result = _run_git(["rev-parse", "HEAD"], target_dir)
        if result.returncode == 0:
            entry["commit_sha"] = result.stdout.strip()[:8]

        _save_registry(registry)


def cmd_list(args) -> None:
    """List all test projects."""
    from src.cli.project_registry import list_projects

    projects = list_projects()
    test_projects = [p for p in projects if p.get("source_type") == "github"]

    if not test_projects:
        print("No test projects found.")
        print("  Add one: ais-rts test-projects add <github-url>")
        return

    print(f"📋 Test Projects ({len(test_projects)})")
    print("=" * 70)
    for p in test_projects:
        status_icon = {
            "completed": "✅", "scanning": "🔄",
            "not_scanned": "⬜", "failed": "❌",
        }.get(p.get("scan_status", ""), "⬜")

        source = p.get("repo_full_name", p.get("source_url", "unknown"))
        sha = p.get("commit_sha", "")
        print(f"  {status_icon} {p['project_name']}")
        print(f"     Source: {source}  {f'({sha})' if sha else ''}")
        print(f"     Status: {p.get('scan_status', 'unknown')}  "
              f"Scans: {p.get('scan_count', 0)}  "
              f"Last: {p.get('last_scan', 'never')}")
        print()


def cmd_remove(args) -> None:
    """Remove a test project (delete clone + unregister)."""
    import shutil
    from src.cli.project_registry import list_projects, _load_registry, _save_registry

    name = args.name
    projects = list_projects()
    target = next(
        (p for p in projects if p["project_name"] == name and p.get("source_type") == "github"),
        None,
    )

    if not target:
        print(f"❌ Test project '{name}' not found.")
        sys.exit(1)

    project_path = Path(target["project_root"])
    if project_path.exists():
        print(f"  🗑 Deleting {project_path}...")
        shutil.rmtree(project_path, ignore_errors=True)

    # Remove from registry
    registry = _load_registry()
    project_id = str(project_path.resolve())
    if project_id in registry["projects"]:
        del registry["projects"][project_id]
        _save_registry(registry)

    print(f"  ✅ Removed {name}")


def cmd_update(args) -> None:
    """Update a test project: git pull + re-scan."""
    from src.cli.project_registry import list_projects, update_scan_status

    name = args.name
    projects = list_projects()
    target = next(
        (p for p in projects if p["project_name"] == name and p.get("source_type") == "github"),
        None,
    )

    if not target:
        print(f"❌ Test project '{name}' not found.")
        sys.exit(1)

    target_dir = Path(target["project_root"])
    if not target_dir.exists():
        print(f"❌ Directory {target_dir} not found. Clone first: ais-rts test-projects add")
        sys.exit(1)

    # Pull latest
    print(f"  🔄 Pulling latest for {name}...")
    result = _run_git(["pull", "--ff-only"], target_dir)
    if result.returncode != 0:
        print(f"  ⚠ Pull failed: {result.stderr[:200]}")
        print(f"  Continuing with existing code...")

    # Update scan status
    update_scan_status(str(target_dir), "scanning")

    # Re-scan
    print(f"  🔬 Re-scanning {name}...")
    scan_result = _run_cli(
        ["analyze", "--data-root", str(target_dir / "data")],
        cwd=target_dir,
    )
    if scan_result.returncode == 0:
        _run_cli(["project", "--data-root", str(target_dir / "data")], cwd=target_dir)
        update_scan_status(str(target_dir), "completed")
        print(f"  ✅ {name} updated")
    else:
        update_scan_status(str(target_dir), "failed")
        print(f"  ❌ Scan failed")


def cmd_update_all(args) -> None:
    """Update all test projects."""
    from src.cli.project_registry import list_projects

    projects = list_projects()
    test_projects = [p for p in projects if p.get("source_type") == "github"]

    if not test_projects:
        print("No test projects to update.")
        return

    print(f"🔄 Updating {len(test_projects)} test project(s)...")
    for p in test_projects:
        print(f"\n  📦 {p['project_name']}...")
        # Simulate cmd_update for each
        args.name = p["project_name"]
        try:
            cmd_update(args)
        except SystemExit:
            pass  # Continue on individual failures


# ── CLI dispatch ────────────────────────────────────────────────────────────

def register_subparser(subparsers) -> None:
    """Register the test-projects subparser on an argparse subparsers object."""
    p_test = subparsers.add_parser(
        "test-projects",
        help="Manage GitHub repos as AIS-RTS test fixtures",
    )
    test_sub = p_test.add_subparsers(dest="action", help="Action")

    # add
    p_add = test_sub.add_parser("add", help="Clone + scan a GitHub repo as a test project")
    p_add.add_argument("url", help="GitHub URL or owner/repo (e.g., fastapi/fastapi)")
    p_add.add_argument("--name", "-n", help="Project name (default: repo name)")
    p_add.add_argument("--branch", "-b", help="Branch to clone (default: default branch)")
    p_add.add_argument("--depth", "-d", type=int, default=1, help="Shallow clone depth (default: 1)")
    p_add.add_argument("--skip-scan", action="store_true", help="Clone only, skip extraction")
    p_add.add_argument("--skip-pull", action="store_true", help="Skip pulling if already cloned")
    p_add.set_defaults(func=cmd_add)

    # list
    p_list = test_sub.add_parser("list", help="List all test projects")
    p_list.set_defaults(func=cmd_list)

    # remove
    p_remove = test_sub.add_parser("remove", help="Delete clone + unregister")
    p_remove.add_argument("name", help="Project name to remove")
    p_remove.set_defaults(func=cmd_remove)

    # update
    p_update = test_sub.add_parser("update", help="Git pull + re-scan a test project")
    p_update.add_argument("name", help="Project name to update")
    p_update.set_defaults(func=cmd_update)

    # update-all
    p_update_all = test_sub.add_parser("update-all", help="Update all test projects")
    p_update_all.set_defaults(func=cmd_update_all)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="AIS-RTS Test Projects")
    register_subparser(parser)
    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)