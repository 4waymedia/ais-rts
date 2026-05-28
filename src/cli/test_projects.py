#!/usr/bin/env python3
"""GitHub repo test project management — clone, scan, register, list, remove, update."""

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse

PROJECT_ROOT = Path(__file__).parent.parent.parent
TESTS_DIR = PROJECT_ROOT / "tests" / "fixtures"


def _parse_repo_url(url: str) -> Dict[str, str]:
    url = url.strip().rstrip("/")
    if "/" in url and not url.startswith("http") and not url.startswith("git@"):
        owner, repo = url.split("/")[:2]
        return {"owner": owner, "repo": repo.replace(".git", ""), "clone_url": f"https://github.com/{owner}/{repo.replace('.git', '')}.git", "full_name": f"{owner}/{repo.replace('.git', '')}"}
    parsed = urlparse(url)
    parts = parsed.path.rstrip("/").replace(".git", "").strip("/").split("/")
    if len(parts) >= 2:
        owner, repo = parts[-2], parts[-1]
        clone_url = url if url.endswith(".git") else f"{url.rstrip('/')}.git"
        if url.startswith("git@"): clone_url = url
        return {"owner": owner, "repo": repo, "clone_url": clone_url, "full_name": f"{owner}/{repo}"}
    raise ValueError(f"Could not parse repo URL: {url}")


def _git(args, cwd):
    return subprocess.run(["git"] + args, capture_output=True, text=True, timeout=60, cwd=str(cwd))


def _pypath_env():
    env = os.environ.copy()
    proj = str(PROJECT_ROOT)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{proj}{os.pathsep}{existing}" if existing else proj
    return env


def cmd_add(args) -> None:
    info = _parse_repo_url(args.url)
    name = args.name or info["repo"]
    d = TESTS_DIR / name

    if d.exists():
        print(f"  📁 {name} already exists at {d}")
        if not args.skip_pull:
            r = _git(["pull", "--ff-only"], d)
            if r.returncode != 0: print(f"  ⚠ Pull failed")
    else:
        clone_args = ["clone", "--depth", str(args.depth)] + (["--branch", args.branch] if args.branch else []) + [info["clone_url"], str(d)]
        r = _git(clone_args, PROJECT_ROOT)
        if r.returncode != 0:
            r = _git(["clone", info["clone_url"], str(d)], PROJECT_ROOT)
            if r.returncode != 0:
                print(f"  ❌ Clone failed: {r.stderr[:300]}"); sys.exit(1)

    py_count = len(list(d.rglob("*.py")))
    if py_count > 500: print(f"  ⚠ {py_count} Python files — may be slow")

    from src.cli.project_registry import register_project
    register_project(str(d), name, scan_status="scanning")

    if not args.skip_scan:
        data = str(d / "data")
        print(f"  🔬 Scanning {name} ({py_count} files)...")
        sr = subprocess.run([sys.executable, str(PROJECT_ROOT / "src" / "cli" / "main.py"), "analyze", "--data-root", data],
                            capture_output=True, text=True, timeout=300, cwd=str(d), env=_pypath_env())
        if sr.returncode != 0:
            print(f"  ⚠ Extraction failed: {(sr.stderr or sr.stdout or '?')[:300]}")
            from src.cli.project_registry import update_scan_status; update_scan_status(str(d), "failed")
        else:
            print(f"  ✅ Extraction complete")
            print(f"  🧠 Building graph...")
            gr = subprocess.run([sys.executable, str(PROJECT_ROOT / "src" / "graph" / "kuzu_projection.py"), "--data-root", data],
                                capture_output=True, text=True, timeout=300, cwd=str(d), env=_pypath_env())
            if gr.returncode == 0:
                print(f"  ✅ Graph built")
                from src.cli.project_registry import update_scan_status; update_scan_status(str(d), "completed")
            else:
                err = gr.stderr or gr.stdout or "?"
                print(f"  ⚠ Graph failed: {err[-400:]}")
                from src.cli.project_registry import update_scan_status; update_scan_status(str(d), "failed")
    else:
        from src.cli.project_registry import update_scan_status; update_scan_status(str(d), "not_scanned")

    _add_meta(str(d), info)
    print(f"\n  ✅ {name} ready — {py_count} files — {d}")


def _add_meta(root, info):
    from src.cli.project_registry import _load_registry, _save_registry
    reg = _load_registry()
    pid = str(Path(root).resolve())
    if pid in reg["projects"]:
        e = reg["projects"][pid]
        e["source_url"] = f"https://github.com/{info['full_name']}"
        e["source_type"] = "github"
        e["repo_full_name"] = info["full_name"]
        e["repo_owner"] = info["owner"]
        e["clone_url"] = info["clone_url"]
        e["added_at"] = e.get("added_at") or datetime.now(timezone.utc).isoformat()
        r = _git(["rev-parse", "HEAD"], Path(root))
        if r.returncode == 0: e["commit_sha"] = r.stdout.strip()[:8]
        _save_registry(reg)


def cmd_list(args) -> None:
    from src.cli.project_registry import list_projects
    ps = [p for p in list_projects() if p.get("source_type") == "github"]
    if not ps: print("No test projects."); return
    print(f"📋 Test Projects ({len(ps)})"); print("=" * 70)
    for p in ps:
        i = {"completed":"✅","scanning":"🔄","not_scanned":"⬜","failed":"❌"}.get(p.get("scan_status",""),"⬜")
        s = p.get("repo_full_name", "?"); sha = p.get("commit_sha","")
        print(f"  {i} {p['project_name']}"); print(f"     {s}  {sha}")


def cmd_remove(args) -> None:
    import shutil
    from src.cli.project_registry import list_projects, _load_registry, _save_registry
    t = next((p for p in list_projects() if p["project_name"]==args.name and p.get("source_type")=="github"), None)
    if not t: print(f"❌ Not found: {args.name}"); sys.exit(1)
    pp = Path(t["project_root"])
    if pp.exists(): shutil.rmtree(pp, ignore_errors=True)
    reg = _load_registry(); pid = str(pp.resolve())
    if pid in reg["projects"]: del reg["projects"][pid]; _save_registry(reg)
    print(f"  ✅ Removed {args.name}")


def cmd_update(args) -> None:
    from src.cli.project_registry import list_projects, update_scan_status
    t = next((p for p in list_projects() if p["project_name"]==args.name and p.get("source_type")=="github"), None)
    if not t: print(f"❌ Not found"); sys.exit(1)
    d = Path(t["project_root"])
    if not d.exists(): print(f"❌ Dir missing"); sys.exit(1)
    r = _git(["pull", "--ff-only"], d)
    if r.returncode != 0: print(f"  ⚠ Pull failed")
    update_scan_status(str(d), "scanning")
    data = str(d / "data")
    sr = subprocess.run([sys.executable, str(PROJECT_ROOT / "src" / "cli" / "main.py"), "analyze", "--data-root", data],
                        capture_output=True, text=True, timeout=300, cwd=str(d), env=_pypath_env())
    if sr.returncode == 0:
        subprocess.run([sys.executable, str(PROJECT_ROOT / "src" / "graph" / "kuzu_projection.py"), "--data-root", data],
                       capture_output=True, text=True, timeout=300, cwd=str(d), env=_pypath_env())
        update_scan_status(str(d), "completed"); print(f"  ✅ Updated")
    else:
        update_scan_status(str(d), "failed"); print(f"  ❌ Scan failed")


def cmd_update_all(args) -> None:
    from src.cli.project_registry import list_projects
    ps = [p for p in list_projects() if p.get("source_type") == "github"]
    if not ps: return
    for p in ps:
        args.name = p["project_name"]
        try: cmd_update(args)
        except SystemExit: pass


def register_subparser(subparsers) -> None:
    p = subparsers.add_parser("test-projects", help="Manage GitHub repos as AIS-RTS test fixtures")
    s = p.add_subparsers(dest="action")
    a = s.add_parser("add", help="Clone + scan a GitHub repo"); a.add_argument("url"); a.add_argument("--name","-n"); a.add_argument("--branch","-b"); a.add_argument("--depth","-d",type=int,default=1); a.add_argument("--skip-scan",action="store_true"); a.add_argument("--skip-pull",action="store_true"); a.set_defaults(func=cmd_add)
    s.add_parser("list").set_defaults(func=cmd_list)
    r = s.add_parser("remove"); r.add_argument("name"); r.set_defaults(func=cmd_remove)
    u = s.add_parser("update"); u.add_argument("name"); u.set_defaults(func=cmd_update)
    s.add_parser("update-all").set_defaults(func=cmd_update_all)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    register_subparser(parser)
    args = parser.parse_args()
    if not hasattr(args, "func"): parser.print_help(); sys.exit(1)
    args.func(args)