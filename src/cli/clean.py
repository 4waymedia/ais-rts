#!/usr/bin/env python3
# File: clean.py
# Location: src/cli/
# Description: AIS-RTS cleanup tool — tiered development artifact cleanup (Tier 1/2/3).
#              Implements docs/15_cleanup_and_maintenance.md specification.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import argparse
import os
import shutil
import sys
from pathlib import Path
from typing import List, Set

PROJECT_ROOT = Path(__file__).parent.parent.parent

# ── Tier Definitions ───────────────────────────────────────────────────────

TIER1_PATTERNS = [
    "__pycache__",
    "*.pyc",
    "*.pyo",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".cache",
    "*.tmp",
    "*.temp",
    "*.log",
    ".DS_Store",
    "Thumbs.db",
]

TIER1_EXCLUDE = [
    "tests/fixtures",
    ".git",
    "node_modules",
]

TIER2_PATTERNS = [
    "data/extracted/*.json",
    "data/measurement/sessions/*.json",
]

TIER2_KEEP_LATEST = [
    "data/extracted",
    "data/measurement/sessions",
]

TIER3_PATTERNS = [
    "data/graph/*.kuzudb",
]

TIER3_EXCLUDE = [
    "tests/fixtures/expected",
    "src",
    "docs",
    ".git",
    "hooks",
    "scripts",
]


def find_targets(patterns: List[str], exclude: List[str], root: Path = PROJECT_ROOT) -> Set[Path]:
    """Find files/dirs matching patterns, excluding specified paths."""
    targets: Set[Path] = set()

    for pattern in patterns:
        if "*" in pattern:
            # Glob pattern
            for match in root.glob(pattern):
                if not any(ex in str(match) for ex in exclude):
                    targets.add(match)
        else:
            # Recursive directory search
            for d in root.rglob(pattern):
                if d.name == pattern or d.is_dir() and pattern.endswith("/"):
                    if not any(ex in str(d) for ex in exclude):
                        targets.add(d)

    return targets


def estimate_size(targets: Set[Path]) -> int:
    """Estimate total bytes that would be freed."""
    total = 0
    for t in targets:
        if t.is_file():
            total += t.stat().st_size
        elif t.is_dir():
            for f in t.rglob("*"):
                if f.is_file():
                    total += f.stat().st_size
    return total


def format_size(bytes_val: int) -> str:
    """Format bytes to human readable."""
    for unit in ["B", "KB", "MB", "GB"]:
        if bytes_val < 1024:
            return f"{bytes_val:.1f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.1f} TB"


def clean_tier(tier: int, dry_run: bool = True) -> int:
    """Execute cleanup for the specified tier."""
    if tier == 1:
        patterns = TIER1_PATTERNS
        exclude = TIER1_EXCLUDE
        tier_name = "Tier 1 — Safe Cache Cleanup"
    elif tier == 2:
        patterns = TIER2_PATTERNS
        exclude = TIER1_EXCLUDE
        tier_name = "Tier 2 — Smart Generated Artifact Cleanup"
    elif tier == 3:
        patterns = TIER3_PATTERNS
        exclude = TIER3_EXCLUDE
        tier_name = "Tier 3 — Large Rebuildable Artifact Cleanup"
    else:
        print(f"Error: Unknown tier {tier}")
        return 1

    print(f"🧹 {tier_name}")
    if dry_run:
        print("   Mode: DRY RUN (no files will be deleted)")
    print()

    targets = find_targets(patterns, exclude)
    size = estimate_size(targets)

    if not targets:
        print("   No targets found.")
        return 0

    print(f"   Found {len(targets)} targets ({format_size(size)}):")
    for t in sorted(targets, key=str)[:20]:
        print(f"     {'📁' if t.is_dir() else '📄'} {t.relative_to(PROJECT_ROOT)}")
    if len(targets) > 20:
        print(f"     ... and {len(targets) - 20} more")

    if dry_run:
        print(f"\n   Would recover: {format_size(size)}")
        print(f"   Run without --dry-run to delete.")
        return 0

    # Execute deletion
    deleted = 0
    errors = 0
    for t in targets:
        try:
            if t.is_dir():
                shutil.rmtree(t)
            else:
                t.unlink()
            deleted += 1
        except Exception as e:
            print(f"     ⚠ Error deleting {t}: {e}")
            errors += 1

    print(f"\n   Deleted: {deleted} targets")
    print(f"   Recovered: {format_size(size)}")
    if errors:
        print(f"   Errors: {errors}")
        return 1
    return 0


def cmd_status():
    """Show project size breakdown by category."""
    print("📊 AIS-RTS Project Size Summary")
    print("=" * 50)

    categories = {
        "data/graph": "Graph Database",
        "data/extracted": "Extraction Outputs",
        "data/measurement": "Measurement Sessions",
        "data/semantic": "Semantic Classification",
        "data/derived": "Derived Relationships",
        "__pycache__": "Python Bytecode Caches",
        ".pytest_cache": "Test Caches",
        "venv": "Virtual Environment",
        "node_modules": "Frontend (Node.js)",
        "frontend/.next": "Frontend Build",
    }

    total = 0
    for path, label in categories.items():
        p = PROJECT_ROOT / path
        if p.exists():
            size = sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
            total += size
            print(f"  {label:<30} {format_size(size):>10}")
        else:
            print(f"  {label:<30} {'missing':>10}")

    print("-" * 50)
    print(f"  {'Total':<30} {format_size(total):>10}")


def main():
    parser = argparse.ArgumentParser(description="AIS-RTS Cleanup Tool")
    subparsers = parser.add_subparsers(dest="command")

    p_clean = subparsers.add_parser("clean", help="Run cleanup")
    p_clean.add_argument("--tier", type=int, choices=[1, 2, 3], default=1, help="Cleanup tier (1-3)")
    p_clean.add_argument("--dry-run", action="store_true", default=True, help="Preview only (default)")
    p_clean.add_argument("--yes", action="store_true", help="Execute cleanup")
    p_clean.set_defaults(func=lambda a: sys.exit(clean_tier(a.tier, not a.yes)))

    p_status = subparsers.add_parser("status", help="Show project size breakdown")
    p_status.set_defaults(func=lambda a: cmd_status())

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        return
    args.func(args)


if __name__ == "__main__":
    main()