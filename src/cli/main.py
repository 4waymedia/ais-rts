#!/usr/bin/env python3
# File: main.py
# Location: src/cli/
# Description: Unified CLI for AIS-RTS — analyze, scope, init, status
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import argparse
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent.parent


def cmd_analyze(args):
    """Run the full extraction pipeline."""
    script = PROJECT_ROOT / "scripts" / "run_all_extractors.py"
    if not script.exists():
        print(f"Error: {script} not found")
        sys.exit(1)
    subprocess.run([sys.executable, str(script), "--data-root", args.data_root])


def cmd_scope(args):
    """Run scope resolution for a natural language query."""
    scope_script = PROJECT_ROOT / "src" / "scope" / "scope_engine.py"
    if not scope_script.exists():
        print(f"Error: {scope_script} not found")
        sys.exit(1)

    cmd = [
        sys.executable, str(scope_script),
        "--db-path", args.db_path,
        "--request", args.request,
    ]
    if args.output:
        cmd.extend(["--output", args.output])
    subprocess.run(cmd)


def cmd_init(args):
    """Run progressive initialization."""
    init_script = PROJECT_ROOT / "src" / "initialization" / "progressive_init.py"
    if not init_script.exists():
        print(f"Error: {init_script} not found")
        sys.exit(1)

    cmd = [
        sys.executable, str(init_script),
        "--mode", args.mode,
        "--db-path", args.db_path,
        "--depth", str(args.depth),
    ]
    if args.target:
        cmd.extend(["--target", args.target])
    if args.request:
        cmd.extend(["--request", args.request])
    if args.output:
        cmd.extend(["--output", args.output])
    subprocess.run(cmd)


def cmd_project(args):
    """Build or rebuild the Kùzu graph projection."""
    proj_script = PROJECT_ROOT / "src" / "graph" / "kuzu_projection.py"
    if not proj_script.exists():
        print(f"Error: {proj_script} not found")
        sys.exit(1)
    subprocess.run([sys.executable, str(proj_script), "--data-root", args.data_root])


def cmd_status(args):
    """Show AIS-RTS project status."""
    data = PROJECT_ROOT / "data"
    extracted = data / "extracted"
    graph = data / "graph" / "ais_rts.kuzudb"

    print("AIS-RTS Status")
    print("=" * 40)
    print(f"Project: {PROJECT_ROOT.name}")

    # Check extraction data
    artifacts = {
        "📄 Project Manifest": extracted / "project_manifest.json",
        "📂 Folders": extracted / "folders.json",
        "📄 Files": extracted / "files.json",
        "🔣 Symbols": extracted / "symbols.json",
        "📥 Imports": extracted / "imports.json",
        "⚙️ Config Keys": extracted / "config_keys.json",
        "🗄️ Data Entities": extracted / "data_entities.json",
        "🔗 Endpoints": extracted / "endpoints.json",
        "🏷️ File Semantics": PROJECT_ROOT / "data" / "semantic" / "file_semantics.json",
        "🔣 Symbol Semantics": PROJECT_ROOT / "data" / "semantic" / "symbol_semantics.json",
        "📊 Derived Relationships": PROJECT_ROOT / "data" / "derived" / "impact_relationships.json",
    }

    print("\n📦 Canonical Data:")
    for label, path in artifacts.items():
        status = "✅" if path.exists() else "❌"
        print(f"  {status} {label}")

    print(f"\n🗂️ Graph Database: {'✅ available' if graph.exists() else '❌ missing'}")
    if graph.exists():
        import kuzu
        db = kuzu.Database(str(graph))
        conn = kuzu.Connection(db)
        for table in ["File", "Symbol", "Import", "DataEntity", "Endpoint"]:
            result = conn.execute(f"MATCH (n:{table}) RETURN count(n) as c")
            while result.has_next():
                row = result.get_next()
                print(f"  📊 {table}: {row[0]} nodes")

    print(f"\n🔧 MCP Server: {'✅ registered' if (Path.home() / '.continue' / 'config.yaml').exists() else '❌ not configured'}")
    print("=" * 40)


def main():
    parser = argparse.ArgumentParser(
        description="AIS-RTS — AI Scope Relationship Tracking System",
        prog="ais-rts",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # analyze
    p_analyze = subparsers.add_parser("analyze", help="Run full extraction pipeline")
    p_analyze.add_argument("--data-root", default="data", help="Data directory")
    p_analyze.set_defaults(func=cmd_analyze)

    # scope
    p_scope = subparsers.add_parser("scope", help="Resolve scope for a natural language query")
    p_scope.add_argument("request", help="Natural language request")
    p_scope.add_argument("--db-path", default="data/graph/ais_rts.kuzudb")
    p_scope.add_argument("--output", "-o", default=None)
    p_scope.set_defaults(func=cmd_scope)

    # init
    p_init = subparsers.add_parser("init", help="Progressive initialization scan")
    p_init.add_argument("--mode", "-m", choices=["file", "folder", "request"], default="file")
    p_init.add_argument("--target", "-t", default=None)
    p_init.add_argument("--request", "-r", default=None)
    p_init.add_argument("--db-path", default="data/graph/ais_rts.kuzudb")
    p_init.add_argument("--depth", "-d", type=int, default=1)
    p_init.add_argument("--output", "-o", default=None)
    p_init.set_defaults(func=cmd_init)

    # project
    p_proj = subparsers.add_parser("project", help="Build/rebuild Kùzu graph projection")
    p_proj.add_argument("--data-root", default="data")
    p_proj.set_defaults(func=cmd_project)

    # status
    p_status = subparsers.add_parser("status", help="Show project status")
    p_status.set_defaults(func=cmd_status)

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()