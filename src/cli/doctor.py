# ****************************************************************************************
# File: doctor.py
# Location: src/cli/
# Description: AIS-RTS environment validation tool. Checks Python version, dependencies,
#              Git repo status, extraction artifacts, Kùzu graph health, MCP registration,
#              and frontend availability. Used by `ais-rts doctor` CLI command.
#
# Usage:
#   ais-rts doctor
#   ais-rts doctor --fix
#   ais-rts doctor --json
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


# ── Constants ──────────────────────────────────────────────────────────────

REQUIRED_PYTHON = (3, 10)
REQUIRED_PACKAGES = ["kuzu", "mcp"]
OPTIONAL_PACKAGES = ["qdrant_client", "pre_commit"]
NODE_TABLES = [
    "Project", "Folder", "File", "Symbol", "Import", "ConfigKey",
    "DataEntity", "Endpoint", "Responsibility", "Feature",
    "FileSemantics", "SymbolSemantics", "ExternalDependency",
    "ConfigUsage", "DataEntityUsage",
]
REL_TABLES = [
    "CONTAINS", "FOLDER_CONTAINS", "BELONGS_TO", "DEFINES",
    "IMPORTS", "USES_CONFIG", "USES_ENTITY", "BINDS_TO",
    "HAS_RESPONSIBILITY", "BELONGS_TO_FEATURE", "HAS_SEMANTICS",
    "SYMBOL_HAS_SEMANTICS", "DEPENDS_ON_PKG", "DEPENDS_ON_FILE", "CALLS",
]
EXTRACTION_ARTIFACTS = [
    "extracted/project_manifest.json",
    "extracted/folders.json",
    "extracted/files.json",
    "extracted/symbols.json",
    "extracted/imports.json",
    "extracted/config_keys.json",
    "extracted/data_entities.json",
    "extracted/endpoints.json",
    "extracted/file_type_classifications.json",
]
SEMANTIC_ARTIFACTS = [
    "semantic/responsibilities.json",
    "semantic/features.json",
    "semantic/file_semantics.json",
    "semantic/symbol_semantics.json",
]
DERIVED_ARTIFACTS = [
    "derived/resolved_dependencies.json",
    "derived/impact_relationships.json",
    "derived/scope_candidates.json",
]
VALIDATION_ARTIFACTS = [
    "validation/latest_validation_report.json",
]


# ── Check Functions ────────────────────────────────────────────────────────

def check_python_version() -> Tuple[bool, str]:
    """Verify Python version meets minimum requirement."""
    current = sys.version_info[:2]
    ok = current >= REQUIRED_PYTHON
    msg = f"Python {current[0]}.{current[1]} {'≥' if ok else '<'} {REQUIRED_PYTHON[0]}.{REQUIRED_PYTHON[1]}"
    return ok, msg


def check_package(pkg_name: str) -> Tuple[bool, str]:
    """Check if a Python package is importable."""
    try:
        __import__(pkg_name)
        return True, f"{pkg_name}: installed"
    except ImportError:
        return False, f"{pkg_name}: NOT installed"


def check_git_repo(root: Path) -> Tuple[bool, str]:
    """Verify the project root is a git repository."""
    git_dir = root / ".git"
    ok = git_dir.exists()
    return ok, f"Git repo: {'yes' if ok else 'no'} ({git_dir})"


def check_directory(root: Path, rel_path: str) -> Tuple[bool, str]:
    """Check if a directory exists relative to root."""
    full = root / rel_path
    ok = full.is_dir()
    return ok, f"{rel_path}: {'exists' if ok else 'MISSING'}"


def check_file(root: Path, rel_path: str) -> Tuple[bool, str]:
    """Check if a file exists relative to root."""
    full = root / rel_path
    ok = full.is_file()
    return ok, f"{rel_path}: {'exists' if ok else 'MISSING'}"


def check_kuzu_graph(db_path: Path) -> Tuple[bool, str, Dict[str, Any]]:
    """Verify the Kùzu graph database exists and has expected tables."""
    if not db_path.exists():
        return False, f"Kùzu DB: MISSING ({db_path})", {}

    stats: Dict[str, Any] = {"db_path": str(db_path)}
    try:
        import kuzu
        db = kuzu.Database(str(db_path))
        conn = kuzu.Connection(db)

        # Check node tables
        node_counts = {}
        for table in NODE_TABLES:
            try:
                result = conn.execute(f"MATCH (n:{table}) RETURN count(n) as c")
                while result.has_next():
                    row = result.get_next()
                    node_counts[table] = int(row[0])
            except Exception:
                node_counts[table] = "ERROR"

        # Check relationship tables
        rel_counts = {}
        for table in REL_TABLES:
            try:
                result = conn.execute(f"MATCH ()-[r:{table}]->() RETURN count(r) as c")
                while result.has_next():
                    row = result.get_next()
                    rel_counts[table] = int(row[0])
            except Exception:
                rel_counts[table] = "ERROR"

        stats["node_counts"] = node_counts
        stats["rel_counts"] = rel_counts
        stats["total_nodes"] = sum(v for v in node_counts.values() if isinstance(v, int))
        stats["total_rels"] = sum(v for v in rel_counts.values() if isinstance(v, int))

        missing_nodes = [t for t in NODE_TABLES if node_counts.get(t) == "ERROR"]
        missing_rels = [t for t in REL_TABLES if rel_counts.get(t) == "ERROR"]

        if missing_nodes or missing_rels:
            problems = []
            if missing_nodes:
                problems.append(f"Missing node tables: {missing_nodes}")
            if missing_rels:
                problems.append(f"Missing rel tables: {missing_rels}")
            return False, f"Kùzu DB: INCOMPLETE — {', '.join(problems)}", stats

        return True, f"Kùzu DB: healthy ({stats['total_nodes']} nodes, {stats['total_rels']} edges)", stats
    except ImportError:
        return False, "Kùzu DB: kuzu package not installed", stats
    except Exception as e:
        return False, f"Kùzu DB: ERROR — {e}", stats


def check_mcp_config() -> Tuple[bool, str]:
    """Check if AIS-RTS is registered as an MCP server."""
    # Check common MCP config locations
    locations = [
        Path.home() / ".continue" / "config.yaml",
        Path.home() / ".cline" / "mcp_settings.json",
        Path.home() / ".config" / "cline" / "mcp_settings.json",
        Path.home() / ".vscode" / "mcp.json",
    ]
    found = [str(p) for p in locations if p.exists()]
    if found:
        return True, f"MCP config: found ({', '.join(found)})"
    return False, "MCP config: NOT found"


def check_frontend(root: Path) -> Tuple[bool, str]:
    """Check if the Next.js frontend is available."""
    frontend_dir = root / "frontend"
    if not frontend_dir.is_dir():
        return False, "Frontend: MISSING (frontend/)"

    package_json = frontend_dir / "package.json"
    node_modules = frontend_dir / "node_modules"
    next_config = frontend_dir / "next.config.js"

    issues = []
    if not package_json.is_file():
        issues.append("no package.json")
    if not node_modules.is_dir():
        issues.append("node_modules not installed")
    if not next_config.is_file():
        issues.append("no next.config.js")

    if issues:
        return False, f"Frontend: INCOMPLETE — {', '.join(issues)}"

    return True, "Frontend: available (frontend/)"


def check_pipeline_freshness(root: Path) -> Tuple[bool, str]:
    """Check when the last extraction pipeline ran (manifest timestamp)."""
    manifest = root / "data" / "extracted" / "project_manifest.json"
    if not manifest.is_file():
        return False, "Pipeline: NEVER RUN (no manifest)"

    try:
        with open(manifest, encoding="utf-8") as f:
            data = json.load(f)
        scan_ts = data.get("scanned_at", data.get("scan_timestamp", ""))
        if scan_ts:
            try:
                scan_time = datetime.fromisoformat(scan_ts.replace("Z", "+00:00"))
                age = datetime.now(timezone.utc) - scan_time
                hours = age.total_seconds() / 3600
                if hours < 1:
                    return True, f"Pipeline: fresh ({int(age.total_seconds() // 60)}m ago)"
                elif hours < 24:
                    return True, f"Pipeline: {hours:.1f}h old"
                else:
                    return False, f"Pipeline: STALE ({hours:.1f}h old — re-run `ais-rts analyze`)"
            except (ValueError, TypeError):
                pass
        return True, f"Pipeline: run (unknown age)"
    except Exception:
        return False, "Pipeline: manifest unreadable"


# ── Doctor Runner ──────────────────────────────────────────────────────────

def run_doctor(
    project_root: Optional[Path] = None,
    fix: bool = False,
    json_output: bool = False,
) -> Dict[str, Any]:
    """Run all environment checks and return or print results.

    Args:
        project_root: Project root directory (default: current directory)
        fix: If True, attempt to fix fixable issues
        json_output: If True, print results as JSON

    Returns:
        Dict with check results, summary, and recommendations.
    """
    root = project_root or Path.cwd()
    checks: List[Dict[str, Any]] = []
    all_ok = True
    fixes_applied: List[str] = []

    # Section: Environment
    ok, msg = check_python_version()
    checks.append({"section": "environment", "check": "Python version", "ok": ok, "message": msg})
    if not ok:
        all_ok = False

    for pkg in REQUIRED_PACKAGES:
        ok, msg = check_package(pkg)
        checks.append({"section": "environment", "check": pkg, "ok": ok, "message": msg})
        if not ok:
            all_ok = False
            if fix:
                try:
                    subprocess.run([sys.executable, "-m", "pip", "install", pkg], check=False)
                    fixes_applied.append(f"pip install {pkg}")
                except Exception:
                    pass

    for pkg in OPTIONAL_PACKAGES:
        ok, msg = check_package(pkg)
        checks.append({"section": "environment", "check": pkg, "ok": ok, "message": msg})

    # Section: Project
    ok, msg = check_git_repo(root)
    checks.append({"section": "project", "check": "Git repo", "ok": ok, "message": msg})
    if not ok:
        all_ok = False

    for d in ["src", "data", ".ais-rts"]:
        ok, msg = check_directory(root, d)
        checks.append({"section": "project", "check": d, "ok": ok, "message": msg})
        if not ok and d == ".ais-rts":
            pass  # .ais-rts is created by init

    defaults = [
        ("CLAUDE.md", "project instructions"),
        (".env", "environment config"),
        ("pyproject.toml", "package config"),
        ("requirements.txt", "dependencies"),
    ]
    for path, desc in defaults:
        ok, msg = check_file(root, path)
        checks.append({"section": "project", "check": desc, "ok": ok, "message": msg})

    # Section: Extraction pipeline
    data_root = root / "data"
    for artifact in EXTRACTION_ARTIFACTS:
        ok, msg = check_file(root, f"data/{artifact}")
        checks.append({"section": "extraction", "check": artifact, "ok": ok, "message": msg})
        if not ok:
            all_ok = False

    ok, msg = check_pipeline_freshness(root)
    checks.append({"section": "extraction", "check": "pipeline_freshness", "ok": ok, "message": msg})

    # Section: Semantic
    for artifact in SEMANTIC_ARTIFACTS:
        ok, msg = check_file(root, f"data/{artifact}")
        checks.append({"section": "semantic", "check": artifact, "ok": ok, "message": msg})

    # Section: Derived relationships
    for artifact in DERIVED_ARTIFACTS:
        ok, msg = check_file(root, f"data/{artifact}")
        checks.append({"section": "derived", "check": artifact, "ok": ok, "message": msg})

    # Section: Validation
    for artifact in VALIDATION_ARTIFACTS:
        ok, msg = check_file(root, f"data/{artifact}")
        checks.append({"section": "validation", "check": artifact, "ok": ok, "message": msg})

    # Section: Graph
    db_path = root / ".ais-rts" / "data" / "graph" / "graph.kuzudb"
    if not db_path.exists():
        # Fallback to old path
        db_path = root / "data" / "graph" / "ais_rts.kuzudb"
    graph_ok, graph_msg, graph_stats = check_kuzu_graph(db_path)
    checks.append({
        "section": "graph",
        "check": "Kùzu database",
        "ok": graph_ok,
        "message": graph_msg,
        "stats": graph_stats,
    })
    if not graph_ok:
        all_ok = False

    # Section: MCP
    ok, msg = check_mcp_config()
    checks.append({"section": "mcp", "check": "MCP registration", "ok": ok, "message": msg})

    # Section: Frontend
    ok, msg = check_frontend(root)
    checks.append({"section": "frontend", "check": "Next.js app", "ok": ok, "message": msg})
    if not ok:
        all_ok = False
        if fix and "node_modules not installed" in msg:
            try:
                subprocess.run(["npm", "install"], cwd=str(root / "frontend"), check=False)
                fixes_applied.append("npm install in frontend/")
            except Exception:
                pass

    # Build result
    sections = {}
    for c in checks:
        sec = c["section"]
        if sec not in sections:
            sections[sec] = []
        sections[sec].append(c)

    failed_checks = [c for c in checks if not c["ok"]]
    recommendations: List[str] = []

    if any("Python" in c["check"] and not c["ok"] for c in checks):
        recommendations.append("Upgrade Python to 3.10+")
    if any(c["check"] == "kuzu" and not c["ok"] for c in checks):
        recommendations.append("pip install kuzu")
    if any(c["check"] == "mcp" and not c["ok"] for c in checks):
        recommendations.append("pip install mcp")
    if any("project_manifest.json" in c["check"] and not c["ok"] for c in checks):
        recommendations.append("Run `ais-rts analyze` to extract project data")
    if any("impact_relationships.json" in c["check"] and not c["ok"] for c in checks):
        recommendations.append("Run `ais-rts analyze` with derived relationships stage")
    if not graph_ok:
        recommendations.append("Run `ais-rts project` to build the Kùzu graph")
    if any("Frontend" in c["check"] and not c["ok"] for c in checks):
        recommendations.append("Run `cd frontend && npm install` to prepare dashboard")

    status = "healthy" if all_ok else "needs_attention"
    if len(failed_checks) >= 5:
        status = "critical"

    result = {
        "status": status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "project_root": str(root),
        "sections": sections,
        "failed_checks": len(failed_checks),
        "total_checks": len(checks),
        "recommendations": recommendations,
        "fixes_applied": fixes_applied if fix else [],
    }

    if json_output:
        print(json.dumps(result, indent=2))
    else:
        _print_pretty(result)

    return result


def _print_pretty(result: Dict[str, Any]) -> None:
    """Print doctor results in a readable terminal format."""
    status_icon = "✅" if result["status"] == "healthy" else "⚠️" if result["status"] == "needs_attention" else "🔴"
    print(f"\n{status_icon}  AIS-RTS Doctor — {result['status'].upper()}")
    print(f"   Project: {result['project_root']}")
    print(f"   Checks: {result['total_checks'] - result['failed_checks']}/{result['total_checks']} passed")
    print("=" * 60)

    for section, checks in result["sections"].items():
        print(f"\n  [{section.upper()}]")
        for c in checks:
            icon = "✅" if c["ok"] else "❌"
            print(f"    {icon} {c['message']}")
            if "stats" in c and c["stats"]:
                stats = c["stats"]
                if "total_nodes" in stats:
                    print(f"       Nodes: {stats['total_nodes']} total")
                if "total_rels" in stats:
                    print(f"       Edges: {stats['total_rels']} total")

    if result["fixes_applied"]:
        print(f"\n  [FIXES APPLIED]")
        for fix in result["fixes_applied"]:
            print(f"    🔧 {fix}")

    if result["recommendations"]:
        print(f"\n  [RECOMMENDATIONS]")
        for i, rec in enumerate(result["recommendations"], 1):
            print(f"    {i}. {rec}")

    print("\n" + "=" * 60)
    if result["status"] == "healthy":
        print("✅ AIS-RTS is ready for development.")
    elif result["status"] == "needs_attention":
        print(f"⚠️  {result['failed_checks']} issue(s) found. Review recommendations above.")
    else:
        print(f"🔴 CRITICAL: {result['failed_checks']} issues found. Follow recommendations.")

    print()


# ── CLI Entry ──────────────────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser(description="AIS-RTS Environment Doctor")
    parser.add_argument("--project-root", "-p", default=None, help="Project root directory")
    parser.add_argument("--fix", action="store_true", help="Attempt to fix fixable issues")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    root = Path(args.project_root).resolve() if args.project_root else Path.cwd()
    run_doctor(project_root=root, fix=args.fix, json_output=args.json)


if __name__ == "__main__":
    main()