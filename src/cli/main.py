#!/usr/bin/env python3
# File: main.py
# Location: src/cli/
# Description: Unified CLI for AIS-RTS — analyze, scope, init, project, status
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import argparse
import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent.parent

# Project-local AIS-RTS artifacts should live under .ais-rts/ by default.
# Kùzu 0.11.3 on Windows can crash for the specific filename
# `ais_rts.kuzudb` in some project paths, so use a neutral filename.
DEFAULT_DATA_ROOT = ".ais-rts/data"
DEFAULT_GRAPH_DB_NAME = "graph.kuzudb"


def _default_db_path(data_root: str) -> Path:
    """Return the default Kùzu database path for a data root."""
    return Path(data_root).resolve() / "graph" / DEFAULT_GRAPH_DB_NAME


def _run_subprocess(cmd: list, description: str) -> int:
    """Run a subprocess and handle errors consistently."""
    result = subprocess.run(cmd, capture_output=False)
    if result.returncode != 0:
        print(f"Error: {description} failed with exit code {result.returncode}", file=sys.stderr)
        sys.exit(result.returncode)
    return result.returncode


def _check_script(script_path: Path, name: str) -> None:
    """Verify a script exists and is readable."""
    if not script_path.exists():
        print(f"Error: {name} not found at {script_path}", file=sys.stderr)
        print(f"  Run: python scripts/run_all_extractors.py first", file=sys.stderr)
        sys.exit(1)


def cmd_analyze(args):
    """Run the full extraction pipeline."""
    script = PROJECT_ROOT / "scripts" / "run_all_extractors.py"
    _check_script(script, "run_all_extractors.py")
    _run_subprocess([sys.executable, str(script), "--data-root", args.data_root],
                    "extraction pipeline")


def cmd_scope(args):
    """Run scope resolution for a natural language query."""
    scope_script = PROJECT_ROOT / "src" / "scope" / "scope_engine.py"
    _check_script(scope_script, "scope_engine.py")

    # Check graph exists
    db_path = Path(args.db_path)
    if not db_path.exists():
        print(f"Error: Kùzu graph not found at {db_path}", file=sys.stderr)
        print(f"  Run: python src/graph/kuzu_projection.py --data-root data", file=sys.stderr)
        sys.exit(1)

    # Use the scope engine directly for verbose mode
    if args.verbose:
        sys.path.insert(0, str(PROJECT_ROOT / "src" / "scope"))
        sys.path.insert(0, str(PROJECT_ROOT / "src" / "graph"))
        from scope_engine import ScopeResolver, ScopePacketBuilder, classify_intent, extract_entities

        intent = classify_intent(args.request)
        print("\n🔍 Intent Analysis:")
        print(f"  Type: {intent['type']}")
        print(f"  Confidence: {intent['confidence']}")
        print(f"  Matched Features: {intent['matched_features'] or 'none'}")
        print(f"  Keywords: {intent['keywords'][:5]}")
        print(f"  Strategy: {intent['suggested_query_strategy']}")

        entities = intent.get("entities", {})
        if entities.get("file_paths"):
            print(f"  File paths: {entities['file_paths']}")
        if entities.get("class_names"):
            print(f"  Class names: {entities['class_names']}")
        if entities.get("config_keys"):
            print(f"  Config keys: {entities['config_keys']}")

        resolver = ScopeResolver(str(db_path))
        builder = ScopePacketBuilder(resolver)
        packet = builder.build_scope_packet(
            request_text=args.request,
            request_id="req_cli_001",
            project_id="ais-rts",
        )
        resolver.close()

        if args.format == "text":
            _print_scope_text(packet)
        elif args.format == "markdown":
            _print_scope_markdown(packet)
        else:
            _print_scope_json(packet)
        return

    # Standard mode: delegate to scope_engine
    cmd = [
        sys.executable, str(scope_script),
        "--db-path", args.db_path,
        "--request", args.request,
    ]
    if args.output:
        cmd.extend(["--output", args.output])
    _run_subprocess(cmd, "scope resolution")


def _print_scope_text(packet: dict):
    """Print scope packet in human-readable text format."""
    intent = packet.get("resolved_intent", {})
    print(f"\n📋 Scope: \"{packet.get('request_text', '')[:80]}\"")
    print(f"   Intent: {intent.get('type', 'unknown')} (confidence: {intent.get('confidence', 0)})")
    print(f"   Features: {', '.join(packet.get('matched_features', [])) or 'none'}")

    stats = packet.get("statistics", {})
    print(f"\n📊 Summary: {stats.get('total_files', 0)} files, "
          f"{stats.get('total_symbols', 0)} symbols, "
          f"{stats.get('total_endpoints', 0)} endpoints, "
          f"{stats.get('total_configs', 0)} configs, "
          f"{stats.get('total_entities', 0)} entities")

    print(f"\n📁 Core Files:")
    for f in packet.get("core_files", [])[:10]:
        features = ", ".join(f.get("feature_ids", []))
        resp = ", ".join(f.get("responsibility_ids", []))
        print(f"  • {f.get('file_id')} ({features} | {resp})")

    if packet.get("likely_impacts"):
        print(f"\n⚠️ Likely Impacts: {len(packet['likely_impacts'])} files")
        for f in packet["likely_impacts"][:5]:
            print(f"  • {f}")

    configs = packet.get("config_keys", [])
    if configs:
        print(f"\n⚙️ Config Keys: {', '.join(configs[:10])}")

    entities = packet.get("data_entities", [])
    if entities:
        print(f"\n🗄️ Data Entities: {len(entities)} entities")


def _print_scope_markdown(packet: dict):
    """Print scope packet in Markdown format."""
    intent = packet.get("resolved_intent", {})
    stats = packet.get("statistics", {})

    print(f"# Scope: {packet.get('request_text', '')}")
    print()
    print(f"**Intent:** {intent.get('type', 'unknown')} (confidence: {intent.get('confidence', 0)})")
    print(f"**Features:** {', '.join(packet.get('matched_features', [])) or 'none'}")
    print()
    print(f"## Summary")
    print(f"- {stats.get('total_files', 0)} files")
    print(f"- {stats.get('total_symbols', 0)} symbols")
    print(f"- {stats.get('total_endpoints', 0)} endpoints")
    print(f"- {stats.get('total_configs', 0)} config keys")
    print(f"- {stats.get('total_entities', 0)} data entities")
    print()
    print("## Core Files")
    for f in packet.get("core_files", [])[:10]:
        print(f"- `{f.get('file_id')}`")
    print()
    if packet.get("likely_impacts"):
        print("## Likely Impacts")
        for f in packet["likely_impacts"][:5]:
            print(f"- `{f}`")


def _print_scope_json(packet: dict):
    """Print scope packet as JSON."""
    print(json.dumps(packet, indent=2))


def cmd_init(args):
    """Bootstrap a project for AIS-RTS — creates .ais-rts/, scans, builds graph."""
    project_root = Path(args.project_root or ".").resolve()
    project_name = args.name or project_root.name
    data_dir = str(Path(args.data_root or DEFAULT_DATA_ROOT).resolve())

    # Step 1: Create directory structure + config
    print(f"\n🚀 Bootstrapping AIS-RTS for: {project_name}")
    print(f"   Root: {project_root}")
    print()

    from src.cli.init_project import init_project
    result = init_project(str(project_root), project_name, force=args.force)
    if result["status"] == "already_initialized" and not args.force:
        print(f"⚠ {result['warnings'][0]}")
        print("   Run 'ais-rts init --force' to reinitialize, or just run:")
        print(f"   ais-rts analyze")
        print(f"   ais-rts project")
        return

    print(f"✅ Created .ais-rts/ workspace ({len(result['created_paths'])} directories)")

    # Set PYTHONPATH so src.* imports work
    import os
    init_env = os.environ.copy()
    existing = init_env.get("PYTHONPATH", "")
    proj_str = str(PROJECT_ROOT)
    init_env["PYTHONPATH"] = f"{proj_str}{os.pathsep}{existing}" if existing else proj_str

    # Step 2: Run extraction pipeline
    if not args.skip_scan:
        print(f"\n🔬 Scanning project...")
        scan_result = subprocess.run(
            [
                sys.executable,
                str(PROJECT_ROOT / "scripts" / "run_all_extractors.py"),
                "--data-root",
                data_dir,
            ],
            capture_output=False, cwd=str(project_root), env=init_env,
        )
        if scan_result.returncode != 0:
            print(f"⚠ Extraction completed with warnings (exit {scan_result.returncode})")
        else:
            print(f"✅ Extraction complete")

        # Step 3: Build Kùzu graph
        if not args.skip_graph:
            print(f"\n🧠 Building Kùzu graph...")
            graph_db = str(Path(data_dir) / "graph" / DEFAULT_GRAPH_DB_NAME)
            graph_result = subprocess.run(
                [sys.executable, str(PROJECT_ROOT / "src" / "graph" / "kuzu_projection.py"),
                 "--data-root", data_dir,
                 "--db-path", graph_db],
                capture_output=False, cwd=str(project_root), env=init_env,
            )
            if graph_result.returncode != 0:
                print(f"⚠ Graph build had issues (exit {graph_result.returncode})")
            else:
                print(f"✅ Graph built")

    # Step 4: Register in global project registry
    if not args.skip_register:
        from src.cli.project_registry import register_project, update_scan_status
        register_project(str(project_root), project_name,
                         scan_status="completed" if not args.skip_scan else "not_scanned")
        print(f"\n📋 Registered in project registry")

    # Step 5: Summary
    print(f"\n{'='*50}")
    print(f"✅ {project_name} is ready for AIS-RTS!")
    print()
    print(f"  📊 View status:   ais-rts status")
    print(f"  🔍 Scope query:   ais-rts scope \"refactor the auth layer\" --verbose")
    print(f"  🔎 Quick search:  ais-rts search \"auth endpoints\"")
    print(f"  🖥 Dashboard:      ais-rts dashboard")
    print(f"  🔄 Re-scan:       ais-rts analyze --incremental")
    print(f"{'='*50}")


def cmd_project(args):
    """Build or rebuild the Kùzu graph projection."""
    proj_script = PROJECT_ROOT / "src" / "graph" / "kuzu_projection.py"
    _check_script(proj_script, "kuzu_projection.py")
    # Resolve to absolute paths so the subprocess always finds files
    abs_data = str(Path(args.data_root).resolve())
    abs_db = str(Path(args.db_path).resolve()) if getattr(args, "db_path", None) else str(_default_db_path(abs_data))
    subprocess.run([sys.executable, str(proj_script),
                    "--data-root", abs_data,
                    "--db-path", abs_db])


def cmd_status(args):
    """Show AIS-RTS project status."""
    data = PROJECT_ROOT / "data"
    extracted = data / "extracted"
    graph = data / "graph" / "ais_rts.kuzudb"

    print("AIS-RTS Status")
    print("=" * 40)
    print(f"Project: {PROJECT_ROOT.name}")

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
        try:
            import kuzu
            db = kuzu.Database(str(graph))
            conn = kuzu.Connection(db)
            for table in ["File", "Symbol", "Import", "DataEntity", "Endpoint"]:
                try:
                    result = conn.execute(f"MATCH (n:{table}) RETURN count(n) as c")
                    while result.has_next():
                        row = result.get_next()
                        print(f"  📊 {table}: {row[0]} nodes")
                except Exception:
                    print(f"  📊 {table}: query failed")
        except ImportError:
            print("  ⚠️ kuzu not installed — cannot read node counts")

    mcp_config = Path.home() / ".continue" / "config.yaml"
    print(f"\n🔧 MCP Server: {'✅ registered' if mcp_config.exists() else '❌ not configured'}")
    print("=" * 40)


def cmd_install_hook(args):
    """Install the AIS-RTS pre-commit hook into .git/hooks/pre-commit."""
    hook_source = PROJECT_ROOT / "hooks" / "pre-commit.py"
    hook_target = PROJECT_ROOT / ".git" / "hooks" / "pre-commit"

    if not hook_source.exists():
        print(f"Error: Hook script not found at {hook_source}", file=sys.stderr)
        sys.exit(1)
    if not (PROJECT_ROOT / ".git").exists():
        print("Error: Not a git repository (.git not found)", file=sys.stderr)
        sys.exit(1)

    # Read and write, ensuring it's executable
    content = hook_source.read_text(encoding="utf-8")
    hook_target.parent.mkdir(parents=True, exist_ok=True)
    hook_target.write_text(content, encoding="utf-8")
    hook_target.chmod(0o755)
    print(f"✅ AIS-RTS pre-commit hook installed: {hook_target}")
    print(f"   Strict mode: export AIS_RTS_STRICT=1 to block commits on validation failure")


def cmd_clean(args):
    """Run tiered cleanup of development artifacts."""
    from src.cli.clean import clean_tier, cmd_status as clean_status

    if getattr(args, "status", False):
        clean_status()
    else:
        clean_tier(args.tier, not args.yes)


def cmd_backup(args):
    """Backup and restore operations."""
    from src.cli.backup import create_backup, list_backups, format_size
    if getattr(args, "backup_func", None) == "create":
        label = getattr(args, "label", "")
        metadata = create_backup(label)
        print(f"✅ Backup created: {metadata['backup_name']}")
    else:
        backups = list_backups()
        if not backups:
            print("No backups found. Run `ais-rts backup create`.")
            return
        print(f"📦 Available Backups ({len(backups)})")
        print("=" * 60)
        for b in backups:
            print(f"  {b['backup_name']}  ({format_size(b.get('size_bytes', 0))})")


def cmd_dashboard(args):
    """Start the local AIS-RTS dashboard (Next.js frontend)."""
    dashboard_dir = PROJECT_ROOT / "frontend"
    if not dashboard_dir.exists():
        print("Error: frontend/ directory not found", file=sys.stderr)
        print("  The dashboard is a Next.js app in the frontend/ directory.", file=sys.stderr)
        sys.exit(1)

    npm = "npm.cmd" if sys.platform == "win32" else "npm"

    # Auto-install frontend dependencies if missing
    if not (dashboard_dir / "node_modules").exists():
        print("  📦 Installing frontend dependencies (one-time setup)...")
        result = subprocess.run([npm, "install"], cwd=str(dashboard_dir), capture_output=False)
        if result.returncode != 0:
            print("Error: Failed to install frontend dependencies", file=sys.stderr)
            print("  Run manually: cd frontend && npm install", file=sys.stderr)
            sys.exit(1)
        print("  ✅ Frontend dependencies installed")

    print(f"Starting AIS-RTS dashboard on port {args.port}...")
    print(f"  Open: http://localhost:{args.port}")
    print(f"  Press Ctrl+C to stop")
    _run_subprocess([npm, "run", "dev", "--", "-p", str(args.port)], "dashboard")


def cmd_search(args):
    """Run a semantic search query against the graph."""
    db_path = Path(args.db_path)
    if not db_path.exists():
        print(f"Error: Kùzu graph not found at {db_path}", file=sys.stderr)
        sys.exit(1)

    sys.path.insert(0, str(PROJECT_ROOT / "src" / "scope"))
    sys.path.insert(0, str(PROJECT_ROOT / "src" / "graph"))
    from scope_engine import ScopeResolver, ScopePacketBuilder

    resolver = ScopeResolver(str(db_path))
    builder = ScopePacketBuilder(resolver)
    packet = builder.build_scope_packet(args.query, "req_search", "ais-rts")
    resolver.close()

    stats = packet.get("statistics", {})
    print(f"\n🔍 Search: \"{args.query}\"")
    print(f"   Intent: {packet.get('resolved_intent', {}).get('type', 'unknown')}")
    print(f"   Found: {stats.get('total_files', 0)} files, {stats.get('total_symbols', 0)} symbols")
    print()

    for f in packet.get("core_files", [])[:args.limit]:
        features = ", ".join(f.get("feature_ids", []))
        resp = ", ".join(f.get("responsibility_ids", []))
        print(f"  📄 {f.get('file_id')}  [{features}] [{resp}]")

    if packet.get("config_keys"):
        print(f"\n  ⚙️ Config Keys: {', '.join(packet['config_keys'][:10])}")
    if packet.get("data_entities"):
        print(f"  🗄️ Data Entities: {len(packet['data_entities'])} entities")


def cmd_webhook(args):
    """Start the git webhook server or trigger a pipeline run."""
    webhook_script = PROJECT_ROOT / "src" / "webhook" / "server.py"
    _check_script(webhook_script, "webhook/server.py")

    cmd = [sys.executable, str(webhook_script)]
    if args.trigger:
        cmd.append("--trigger")
        if args.full:
            cmd.append("--full")
    else:
        cmd.extend(["--port", str(args.port)])
        cmd.extend(["--bind", args.bind])
    _run_subprocess(cmd, "webhook server")


def cmd_alerts(args):
    """Run health check and send alerts on failure/staleness."""
    from src.cli.alerts import cmd_check, cmd_test
    if getattr(args, "test", False):
        cmd_test(args)
    else:
        cmd_check(args)


def cmd_test_projects(args):
    """Manage GitHub repos as AIS-RTS test fixtures."""
    sys.path.insert(0, str(PROJECT_ROOT))
    from src.cli.test_projects import cmd_add, cmd_list, cmd_remove, cmd_update, cmd_update_all
    actions = {"add": cmd_add, "list": cmd_list, "remove": cmd_remove, "update": cmd_update, "update-all": cmd_update_all}
    action = getattr(args, "action", None)
    if action in actions:
        actions[action](args)
    else:
        print("Usage: ais-rts test-projects {add|list|remove|update|update-all} [options]")
        print("       ais-rts test-projects add --help     for detailed help")
        sys.exit(0)


def cmd_projects(args):
    """List or register AIS-RTS projects."""
    from src.cli.project_registry import list_projects, register_project

    if args.action == "register":
        if not args.root:
            print("Error: --root is required for register", file=sys.stderr)
            sys.exit(1)
        name = args.name or Path(args.root).resolve().name
        result = register_project(args.root, name)
        print(f"✅ Registered: {name}")
    else:
        projects = list_projects()
        if not projects:
            print("No projects registered.")
            print("  Run: ais-rts init in a project directory")
            return
        print(f"📋 Registered Projects ({len(projects)})")
        print("=" * 50)
        for p in projects:
            icon = {"completed": "✅", "scanning": "🔄", "not_scanned": "⬜"}.get(p.get("scan_status", ""), "⬜")
            print(f"  {icon} {p['project_name']}  ({p.get('scan_status', 'unknown')})")
            print(f"     {p['project_root']}")


def cmd_doctor(args):
    """Run environment validation and diagnose issues."""
    from src.cli.doctor import run_doctor
    root = Path(args.project_root).resolve() if args.project_root else PROJECT_ROOT
    run_doctor(project_root=root, fix=args.fix, json_output=args.json)


def cmd_uninstall(args):
    """Uninstall AIS-RTS from the current project."""
    project_root = Path(args.project_root or ".").resolve()
    import shutil

    removed = []

    # 1. Remove .ais-rts/ directory
    ais_dir = project_root / ".ais-rts"
    if ais_dir.exists():
        shutil.rmtree(ais_dir, ignore_errors=True)
        removed.append(f".ais-rts/ ({ais_dir})")

    # 2. Remove data/ directory (default output)
    data_dir = project_root / "data"
    extracted = data_dir / "extracted"
    if extracted.exists():
        shutil.rmtree(data_dir, ignore_errors=True)
        removed.append(f"data/ ({data_dir})")

    # 3. Remove pre-commit hook
    hook_target = project_root / ".git" / "hooks" / "pre-commit"
    if hook_target.exists():
        hook_target.unlink()
        removed.append("pre-commit hook")

    # 4. Unregister from global project registry
    from src.cli.project_registry import _load_registry, _save_registry
    registry = _load_registry()
    project_id = str(project_root)
    if project_id in registry.get("projects", {}):
        del registry["projects"][project_id]
        _save_registry(registry)
        removed.append("project registry entry")

    if removed:
        print(f"✅ AIS-RTS uninstalled from: {project_root.name}")
        for item in removed:
            print(f"   • Removed {item}")
    else:
        print(f"Nothing to uninstall in: {project_root}")

    # 5. Optional: pip uninstall
    if args.pip:
        print(f"\n📦 To uninstall the ais-rts package itself:")
        print(f"   pip uninstall ais-rts")


def cmd_uninstall_hook(args):
    """Remove the AIS-RTS pre-commit hook from .git/hooks/pre-commit."""
    hook_target = PROJECT_ROOT / ".git" / "hooks" / "pre-commit"
    if hook_target.exists():
        hook_target.unlink()
        print(f"✅ AIS-RTS pre-commit hook removed: {hook_target}")
    else:
        print("No AIS-RTS pre-commit hook found.")


def main():
    parser = argparse.ArgumentParser(
        description="AIS-RTS — AI Scope Relationship Tracking System",
        prog="ais-rts",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # analyze
    p_analyze = subparsers.add_parser("analyze", help="Run full extraction pipeline")
    p_analyze.add_argument("--data-root", default=DEFAULT_DATA_ROOT, help=f"Data directory (default: {DEFAULT_DATA_ROOT})")
    p_analyze.set_defaults(func=cmd_analyze)

    # scope
    p_scope = subparsers.add_parser("scope", help="Resolve scope for a natural language query")
    p_scope.add_argument("request", help="Natural language request")
    p_scope.add_argument("--db-path", default=str(_default_db_path(DEFAULT_DATA_ROOT)))
    p_scope.add_argument("--output", "-o", default=None, help="Output file path")
    p_scope.add_argument("--verbose", "-v", action="store_true", help="Show intent analysis and strategy details")
    p_scope.add_argument("--format", "-f", choices=["json", "text", "markdown"], default="json",
                         help="Output format (default: json)")
    p_scope.set_defaults(func=cmd_scope)

    # init
    p_init = subparsers.add_parser("init", help="Bootstrap a project for AIS-RTS (setup + scan + graph)")
    p_init.add_argument("--project-root", "-p", default=None, help="Project root (default: current directory)")
    p_init.add_argument("--name", "-n", default=None, help="Project name (default: directory name)")
    p_init.add_argument("--data-root", "-d", default=None, help="Data directory (default: .ais-rts/data)")
    p_init.add_argument("--force", "-f", action="store_true", help="Overwrite existing .ais-rts/")
    p_init.add_argument("--skip-scan", action="store_true", help="Skip extraction pipeline")
    p_init.add_argument("--skip-graph", action="store_true", help="Skip Kùzu graph build")
    p_init.add_argument("--skip-register", action="store_true", help="Skip project registry")
    p_init.set_defaults(func=cmd_init)

    # project
    p_proj = subparsers.add_parser("project", help="Build/rebuild Kùzu graph projection")
    p_proj.add_argument("--data-root", default=DEFAULT_DATA_ROOT)
    p_proj.add_argument("--db-path", default=None, help="Kùzu database path (default: <data-root>/graph/graph.kuzudb)")
    p_proj.set_defaults(func=cmd_project)

    # status
    p_status = subparsers.add_parser("status", help="Show project status")
    p_status.set_defaults(func=cmd_status)

    # install-hook
    p_install_hook = subparsers.add_parser("install-hook", help="Install AIS-RTS pre-commit hook")
    p_install_hook.set_defaults(func=cmd_install_hook)

    # uninstall
    p_uninstall = subparsers.add_parser("uninstall", help="Uninstall AIS-RTS from the current project")
    p_uninstall.add_argument("--project-root", "-p", default=None, help="Project root (default: current directory)")
    p_uninstall.add_argument("--pip", action="store_true", help="Show pip uninstall instructions")
    p_uninstall.set_defaults(func=cmd_uninstall)

    # uninstall-hook
    p_uninstall_hook = subparsers.add_parser("uninstall-hook", help="Remove AIS-RTS pre-commit hook")
    p_uninstall_hook.set_defaults(func=cmd_uninstall_hook)

    # clean
    p_clean = subparsers.add_parser("clean", help="Clean development artifacts (Tier 1/2/3)")
    p_clean.add_argument("--tier", type=int, choices=[1, 2, 3], default=1, help="Cleanup tier (1-3)")
    p_clean.add_argument("--dry-run", action="store_true", default=True, help="Preview only (default)")
    p_clean.add_argument("--yes", action="store_true", help="Execute cleanup")
    p_clean.set_defaults(func=cmd_clean)

    # dashboard
    p_dashboard = subparsers.add_parser("dashboard", help="Start local dashboard (Next.js frontend)")
    p_dashboard.add_argument("--port", type=int, default=3000, help="Port for dashboard (default: 3000)")
    p_dashboard.set_defaults(func=cmd_dashboard)

    # search
    p_search = subparsers.add_parser("search", help="Semantic search (resolves scope from NL query)")
    p_search.add_argument("query", help="Natural language search query")
    p_search.add_argument("--db-path", default=str(_default_db_path(DEFAULT_DATA_ROOT)))
    p_search.add_argument("--limit", type=int, default=10, help="Max results")
    p_search.set_defaults(func=cmd_search)

    # webhook
    p_webhook = subparsers.add_parser("webhook", help="Start git webhook server or trigger pipeline")
    p_webhook.add_argument("--port", type=int, default=8099, help="Port for webhook server (default: 8099)")
    p_webhook.add_argument("--bind", default="0.0.0.0", help="Address to bind (default: 0.0.0.0)")
    p_webhook.add_argument("--trigger", action="store_true", help="Trigger a pipeline run instead of starting server")
    p_webhook.add_argument("--full", action="store_true", help="Run full (non-incremental) pipeline with --trigger")
    p_webhook.set_defaults(func=cmd_webhook)

    # alerts
    p_alerts = subparsers.add_parser("alerts", help="Health check + alert notifications (Slack/Discord)")
    p_alerts.add_argument("--test", action="store_true", help="Send a test alert to verify webhook config")
    p_alerts.set_defaults(func=cmd_alerts)

    # test-projects
    p_test_proj = subparsers.add_parser("test-projects", help="Manage GitHub repos as AIS-RTS test fixtures")
    test_sub = p_test_proj.add_subparsers(dest="action", help="Action")
    p_add = test_sub.add_parser("add", help="Clone + scan a GitHub repo as a test project")
    p_add.add_argument("url", help="GitHub URL or owner/repo (e.g., fastapi/fastapi)")
    p_add.add_argument("--name", "-n", help="Project name (default: repo name)")
    p_add.add_argument("--branch", "-b", help="Branch to clone")
    p_add.add_argument("--depth", "-d", type=int, default=1, help="Shallow clone depth (default: 1)")
    p_add.add_argument("--skip-scan", action="store_true", help="Clone only, skip extraction")
    p_add.add_argument("--skip-pull", action="store_true", help="Skip pulling if already cloned")
    p_list = test_sub.add_parser("list", help="List all test projects")
    p_remove = test_sub.add_parser("remove", help="Delete clone + unregister")
    p_remove.add_argument("name", help="Project name to remove")
    p_update = test_sub.add_parser("update", help="Git pull + re-scan a test project")
    p_update.add_argument("name", help="Project name to update")
    p_update_all = test_sub.add_parser("update-all", help="Update all test projects")
    p_test_proj.set_defaults(func=cmd_test_projects)

    # doctor
    p_doctor = subparsers.add_parser("doctor", help="Validate environment and diagnose issues")
    p_doctor.add_argument("--project-root", "-p", default=None, help="Project root directory")
    p_doctor.add_argument("--fix", action="store_true", help="Attempt to fix fixable issues")
    p_doctor.add_argument("--json", action="store_true", help="Output as JSON")
    p_doctor.set_defaults(func=cmd_doctor)

    # projects
    p_projects = subparsers.add_parser("projects", help="List or register projects")
    p_projects.add_argument("action", nargs="?", choices=["list", "register"], default="list")
    p_projects.add_argument("--root", "-r", help="Project root (for register)")
    p_projects.add_argument("--name", "-n", help="Project name (for register)")
    p_projects.set_defaults(func=cmd_projects)

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()