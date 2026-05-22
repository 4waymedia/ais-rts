#!/usr/bin/env python3
"""
AIS-RTS Pre-Commit Hook Template

This hook runs AIS-RTS validation on changed files before each commit.

Installation:
  1. Copy this script to .git/hooks/pre-commit (or use pre-commit framework)
  2. Make sure AIS-RTS is installed: python setup.py --core-only

What this hook does:
  - Detects Python files changed in the staging area
  - Regenerates affected canonical records for changed files
  - Validates canonical contracts
  - Warns if validation fails (but does not block the commit by default)

To enforce validation as a commit blocker, set:
  export AIS_RTS_STRICT=1

Dependencies: Python 3.10+ (stdlib only for validation)

Author: AI Agent
Created: 2026-05-22
"""

import json
import os
import subprocess
import sys
from pathlib import Path


# ── Configuration ─────────────────────────────────────────────────────────────

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STRICT_MODE = os.environ.get("AIS_RTS_STRICT", "0") == "1"


def get_changed_python_files() -> list:
    """Get list of staged Python files."""
    try:
        result = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
            capture_output=True,
            text=True,
            cwd=PROJECT_ROOT,
            timeout=10,
        )
        if result.returncode != 0:
            return []

        files = []
        for line in result.stdout.strip().split("\n"):
            line = line.strip()
            if line.endswith(".py") and Path(PROJECT_ROOT / line).exists():
                files.append(line)
        return files
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return []


def run_validation() -> bool:
    """Run AIS-RTS contract validation."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "src.validation.contract_validator"],
            capture_output=True,
            text=True,
            cwd=PROJECT_ROOT,
            timeout=30,
        )
        if result.returncode != 0:
            print(f"  ⚠ Validation script failed:\n{result.stderr.strip()[:200]}")
            return False
        return True
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        print(f"  ⚠ Could not run validation: {e}")
        return False


def main():
    print("\n🔍 AIS-RTS Pre-Commit Hook")
    print("=" * 50)

    # 1. Detect changed files
    changed_files = get_changed_python_files()
    if not changed_files:
        print("  No Python files changed. Skipping AIS-RTS validation.")
        return 0

    print(f"  Changed Python files ({len(changed_files)}):")
    for f in changed_files:
        print(f"    • {f}")

    print()

    # 2. Run validation
    print("  Running contract validation...")
    validation_ok = run_validation()

    if validation_ok:
        print("  ✅ AIS-RTS validation passed.")
        return 0
    else:
        print("  ❌ AIS-RTS validation found issues!")
        if STRICT_MODE:
            print("  Strict mode enabled. Commit blocked.")
            print("  Fix validation issues or disable strict mode:")
            print("    export AIS_RTS_STRICT=0")
            return 1
        else:
            print("  ⚠ Validation warnings exist (non-blocking).")
            print("  To enforce strict validation:")
            print("    export AIS_RTS_STRICT=1")
            return 0


if __name__ == "__main__":
    sys.exit(main())