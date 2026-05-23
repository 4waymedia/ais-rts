#!/usr/bin/env python3
"""
AIS-RTS Pre-Commit Hook — validates changed scope, contracts, and impact before committing.

What this hook does:
  1. Detects Python files changed in the staging area
  2. Runs contract validation on affected canonical records
  3. Runs impact analysis via Kùzu graph (if built)
  4. Displays scope summary for the commit message
  5. Warns (or blocks, in strict mode) if issues found

Installation:
  python src/cli/main.py install-hook

To enforce validation as a commit blocker:
  export AIS_RTS_STRICT=1

Author: Paul G.
Viber: Claude Code
Git Reviewer: Paul & Grok
Tuner: Local LLM
"""

import json
import os
import subprocess
import sys
from pathlib import Path

# ── Configuration ─────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent
STRICT_MODE = os.environ.get("AIS_RTS_STRICT", "0") == "1"
GRAPH_PATH = PROJECT_ROOT / "data" / "graph" / "ais_rts.kuzudb"


def get_changed_files(extensions: tuple = (".py",)) -> list:
    """Get list of staged files matching given extensions."""
    try:
        result = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"],
            capture_output=True, text=True, cwd=PROJECT_ROOT, timeout=10,
        )
        if result.returncode != 0:
            return []
        files = []
        for line in result.stdout.strip().split("\n"):
            line = line.strip()
            if any(line.endswith(ext) for ext in extensions):
                filepath = PROJECT_ROOT / line
                if filepath.exists():
                    files.append(line)
        return files
    except (subprocess.TimeoutExpired, FileNotFoundError):
        return []


def run_contract_validation() -> tuple:
    """Run contract validation. Returns (success, output_text)."""
    try:
        result = subprocess.run(
            [sys.executable, "-m", "src.validation.contract_validator", "--data-root", "data"],
            capture_output=True, text=True, cwd=PROJECT_ROOT, timeout=60,
        )
        return result.returncode == 0, result.stdout.strip()[:500]
    except (subprocess.TimeoutExpired, FileNotFoundError) as e:
        return False, str(e)


def run_impact_analysis(files: list) -> str:
    """Run impact analysis on changed files via Kùzu graph."""
    if not GRAPH_PATH.exists():
        return "  ⚠ Kùzu graph not built — skipping impact analysis"

    try:
        import kuzu
        db = kuzu.Database(str(GRAPH_PATH))
        conn = kuzu.Connection(db)

        impacted: set = set()
        for fpath in files[:20]:
            norm = fpath.replace("\\", "/")
            result = conn.execute(
                f"MATCH (f:File) WHERE f.path = '{norm}' RETURN f.id"
            )
            file_ids = []
            while result.has_next():
                row = result.get_next()
                file_ids.append(str(row[0]))

            for fid in file_ids:
                ir = conn.execute(
                    f"MATCH (f:File)-[:LIKELY_IMPACTS]->(target:File) "
                    f"WHERE f.id = '{fid}' RETURN target.id"
                )
                while ir.has_next():
                    impacted.add(str(ir.get_next()[0]))

        if impacted:
            return f"  ⚠ Downstream impact: {len(impacted)} files may be affected"
        return "  ✅ No downstream impact detected"
    except ImportError:
        return "  ⚠ kuzu not installed — skipping impact analysis"
    except Exception as e:
        return f"  ⚠ Impact analysis error: {e}"


def generate_scope_summary(files: list) -> str:
    """Generate a suggested commit message scope prefix."""
    if not files:
        return ""
    if len(files) == 1:
        return f"[{files[0]}]"
    dirs = set()
    for f in files[:10]:
        parts = Path(f).parts
        if len(parts) >= 2:
            dirs.add(f"{parts[0]}/{parts[1]}")
        else:
            dirs.add(parts[0])
    if len(dirs) <= 2:
        return f"[{', '.join(sorted(dirs))}]"
    return f"[{len(files)} files across {len(dirs)} modules]"


def main():
    print("\n🔍 AIS-RTS Pre-Commit Hook")
    print("=" * 50)

    # 1. Detect changed files
    changed_py = get_changed_files((".py",))
    changed_all = get_changed_files((".py", ".json", ".yaml", ".yml", ".md", ".txt"))

    if not changed_py:
        if changed_all:
            print(f"  {len(changed_all)} non-Python files changed — skipping validation.")
        else:
            print("  No files changed. Skipping AIS-RTS validation.")
        return 0

    print(f"  Changed Python files ({len(changed_py)}):")
    for f in changed_py[:10]:
        print(f"    • {f}")
    if len(changed_py) > 10:
        print(f"    ... and {len(changed_py) - 10} more")

    # 2. Contract validation
    print(f"\n  📋 Contract Validation:")
    ok, output = run_contract_validation()
    if ok:
        print("  ✅ Contracts valid")
    else:
        print(f"  ⚠ Validation issues detected:")
        print(f"     {output[:300]}")

    # 3. Impact analysis (if graph exists)
    print(f"\n  📊 Impact Analysis:")
    impact = run_impact_analysis(changed_py)
    print(impact)

    # 4. Scope summary
    scope = generate_scope_summary(changed_py)
    if scope:
        print(f"\n  📝 Suggested commit prefix: {scope}")

    # 5. Final status
    print()
    if not ok and STRICT_MODE:
        print("  ❌ Strict mode: commit BLOCKED. Fix validation issues first.")
        return 1
    elif not ok:
        print("  ⚠ Validation warnings exist (non-blocking).")
        print("     Set AIS_RTS_STRICT=1 to enforce blocking.")
    else:
        print("  ✅ AIS-RTS pre-commit check passed.")

    return 0


if __name__ == "__main__":
    sys.exit(main())