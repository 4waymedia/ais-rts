# ****************************************************************************************
# File: setup.py
# Location: ./
# Description: AIS-RTS setup script. Installs core Python dependencies, verifies stdlib
#              requirements, installs Kùzu, and provides optional component installation.
#
# Usage:
#   python setup.py                     # Core + Kùzu (recommended default)
#   python setup.py --core-only         # Only Python extraction/classification packages
#   python setup.py --with-qdrant       # Core + Kùzu + Qdrant vector support
#   python setup.py --with-mcp          # Core + Kùzu + MCP server deps
#   python setup.py --all               # Everything
#
# Design Principles (docs/progressive_initialization.md):
#   - Core install is always stdlib-only (zero external deps for extraction)
#   - Kùzu is the only hard graph dependency
#   - Qdrant, MCP, and git hooks are optional tiers
#   - Every install tier is independently testable
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path


# ── Project Metadata ──────────────────────────────────────────────────────────

PROJECT_NAME = "ais-rts"
PYTHON_MIN_VERSION = (3, 10)
REQUIRED_STDLIB_MODULES = [
    "ast",
    "argparse",
    "datetime",
    "hashlib",
    "json",
    "os",
    "pathlib",
    "re",
    "sqlite3",
    "sys",
    "typing",
]

# ── Package Requirements ──────────────────────────────────────────────────────

# Core packages for extraction/classification/validation (stdlib only)
CORE_PACKAGES = []  # All extraction currently uses stdlib — no pip deps needed

# Kùzu — the graph database for Phase 12
KUZU_PACKAGES = ["kuzu>=0.7.0"]

# Qdrant — optional vector store for semantic search
QDRANT_PACKAGES = ["qdrant-client>=1.9.0"]

# MCP Server — for Phase 15 MCP interface
MCP_PACKAGES = ["mcp>=1.0.0", "httpx>=0.27.0"]

# Git hook tools — for Phase 16 integration
GIT_HOOK_PACKAGES = ["pre-commit>=3.0.0"]

# All packages combined
ALL_PACKAGES = sorted(set(
    CORE_PACKAGES + KUZU_PACKAGES + QDRANT_PACKAGES + MCP_PACKAGES + GIT_HOOK_PACKAGES
))


# ── Terminal Colors ───────────────────────────────────────────────────────────

class Colors:
    GREEN = "\033[92m" if platform.system() != "Windows" else ""
    YELLOW = "\033[93m" if platform.system() != "Windows" else ""
    RED = "\033[91m" if platform.system() != "Windows" else ""
    CYAN = "\033[96m" if platform.system() != "Windows" else ""
    BOLD = "\033[1m" if platform.system() != "Windows" else ""
    RESET = "\033[0m" if platform.system() != "Windows" else ""
    # Windows fallback: no ANSI codes
    if platform.system() == "Windows":
        GREEN = YELLOW = RED = CYAN = BOLD = RESET = ""


def cprint(text: str, color: str = "") -> None:
    """Print with optional color."""
    print(f"{color}{text}{Colors.RESET}")


# ── Utility Functions ─────────────────────────────────────────────────────────

def run_command(cmd: list, desc: str = "") -> bool:
    """Run a command and return success status."""
    if desc:
        cprint(f"  → {desc}...", Colors.CYAN)
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0:
            cprint(f"    FAILED: {result.stderr.strip()}", Colors.RED)
            return False
        if result.stdout.strip():
            print(f"    {result.stdout.strip()}")
        return True
    except FileNotFoundError:
        cprint(f"    Command not found: {cmd[0]}", Colors.RED)
        return False
    except subprocess.TimeoutExpired:
        cprint(f"    Timed out after 120s", Colors.RED)
        return False


def check_python_version() -> bool:
    """Verify Python version meets minimum requirements."""
    version = sys.version_info[:2]
    if version < PYTHON_MIN_VERSION:
        cprint(
            f"Python {PYTHON_MIN_VERSION[0]}.{PYTHON_MIN_VERSION[1]}+ required, "
            f"found {version[0]}.{version[1]}",
            Colors.RED,
        )
        return False
    cprint(f"  Python {version[0]}.{version[1]} OK", Colors.GREEN)
    return True


def check_stdlib_modules() -> bool:
    """Verify all required stdlib modules are available."""
    all_ok = True
    for mod in REQUIRED_STDLIB_MODULES:
        try:
            __import__(mod)
            cprint(f"  {mod} OK", Colors.GREEN)
        except ImportError:
            cprint(f"  {mod} MISSING — this should not happen on standard Python", Colors.RED)
            all_ok = False
    return all_ok


def install_packages(packages: list, upgrade: bool = True) -> bool:
    """Install pip packages."""
    if not packages:
        cprint("  No packages to install", Colors.YELLOW)
        return True

    cmd = [sys.executable, "-m", "pip", "install"]
    if upgrade:
        cmd.append("--upgrade")
    cmd.extend(packages)

    return run_command(cmd, desc=f"Installing {', '.join(packages)}")


def verify_kuvu() -> bool:
    """Verify Kùzu can be imported and has basic functionality."""
    try:
        import kuzu
        version = getattr(kuzu, "__version__", "unknown")
        cprint(f"  Kùzu {version} OK", Colors.GREEN)

        # Quick sanity check: create in-memory database
        db = kuzu.Database(":memory:")
        conn = kuzu.Connection(db)
        # Kùzu v0.11+ uses Cypher syntax without IF NOT EXISTS
        conn.execute("CREATE NODE TABLE test(id INT64, name STRING, PRIMARY KEY(id))")
        conn.execute("CREATE (:test {id: 1, name: 'hello'})")
        result = conn.execute("MATCH (t:test) RETURN t.id, t.name")
        has_rows = result.has_next()
        cprint(f"  Kùzu in-memory DB works (query returned {'yes' if has_rows else 'no'})", Colors.GREEN)
        return True
    except ImportError:
        cprint("  Kùzu not installed", Colors.RED)
        return False
    except Exception as e:
        cprint(f"  Kùzu verification failed: {e}", Colors.RED)
        return False


def verify_sqlite() -> bool:
    """Verify SQLite is available (included with Python stdlib)."""
    try:
        import sqlite3
        version = sqlite3.sqlite_version
        cprint(f"  SQLite {version} OK", Colors.GREEN)
        return True
    except ImportError:
        cprint("  SQLite not available", Colors.RED)
        return False


def verify_qdrant() -> bool:
    """Verify Qdrant client can be imported."""
    try:
        from qdrant_client import QdrantClient
        cprint(f"  Qdrant client OK", Colors.GREEN)
        return True
    except ImportError:
        cprint("  Qdrant client not installed", Colors.YELLOW)
        return False


def verify_mcp() -> bool:
    """Verify MCP packages can be imported."""
    try:
        import mcp
        cprint(f"  MCP SDK {getattr(mcp, '__version__', 'unknown')} OK", Colors.GREEN)
        return True
    except ImportError:
        cprint("  MCP SDK not installed", Colors.YELLOW)
        return False


def verify_pre_commit() -> bool:
    """Verify pre-commit is available."""
    return run_command(["pre-commit", "--version"], desc="Checking pre-commit")


def create_project_directories() -> bool:
    """Ensure all required project directories exist."""
    dirs = [
        "data/extracted",
        "data/semantic",
        "data/derived",
        "data/graph",
        "data/scope",
        "data/validation",
        "src/extractors",
        "src/classifiers",
        "src/graph",
        "src/scope",
        "src/validation",
        "src/cli",
        "src/contracts",
        "tests/utils",
        "scripts",
        "hooks",
    ]
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)
    cprint(f"  Created {len(dirs)} project directories", Colors.GREEN)
    return True


def create_requirements_file(packages: list, filename: str = "requirements.txt") -> bool:
    """Generate a requirements.txt for the installed packages."""
    try:
        import pkg_resources
        installed = {pkg.key: pkg.version for pkg in pkg_resources.working_set}
    except Exception:
        installed = {}

    lines = []
    for pkg in packages:
        name = pkg.split(">=")[0].split("==")[0].strip()
        if name in installed:
            lines.append(f"{name}=={installed[name]}")
        else:
            lines.append(pkg)

    path = Path(filename)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    cprint(f"  Generated {filename} ({len(lines)} packages)", Colors.GREEN)
    return True


def print_banner() -> None:
    """Print the setup banner."""
    banner = f"""
{Colors.CYAN}{Colors.BOLD}╔══════════════════════════════════════════════════════════╗
║            AIS-RTS Setup Script                           ║
║   AI Scope Relationship Tracking System                  ║
╚══════════════════════════════════════════════════════════╝{Colors.RESET}
"""
    print(banner)


def print_summary(
    python_ok: bool,
    stdlib_ok: bool,
    kuzu_ok: bool,
    sqlite_ok: bool,
    qdrant_ok: bool,
    mcp_ok: bool,
    pre_commit_ok: bool,
    mode: str,
) -> None:
    """Print installation summary."""
    def status(ok: bool) -> str:
        return f"{Colors.GREEN}✓{Colors.RESET}" if ok else f"{Colors.RED}✗{Colors.RESET}"

    print(f"\n{Colors.BOLD}Installation Summary ({mode}){Colors.RESET}")
    print(f"  Python ≥3.10:        {status(python_ok)}")
    print(f"  Stdlib modules:      {status(stdlib_ok)}")
    print(f"  SQLite:              {status(sqlite_ok)}")
    print(f"  Kùzu:                {status(kuzu_ok)}")
    if mode in ("qdrant", "all"):
        print(f"  Qdrant:              {status(qdrant_ok)}")
    if mode in ("mcp", "all"):
        print(f"  MCP SDK:             {status(mcp_ok)}")
    if mode in ("all",):
        print(f"  Pre-commit:          {status(pre_commit_ok)}")

    print(f"\n{Colors.BOLD}Next Steps{Colors.RESET}")
    print(f"  Run full project scan:")
    print(f"    python src/extractors/project_manifest_extractor.py")
    print(f"    python src/extractors/file_discovery_extractor.py")
    print(f"    python src/extractors/python_symbol_extractor.py")
    print(f"    # ... then run remaining extractors")
    print(f"  Validate contracts:")
    print(f"    python src/validation/contract_validator.py")
    print(f"  Generate derived relationships (Phase 11):")
    print(f"    python src/graph/derived_relationship_generator.py")
    print(f"  Load into Kùzu (Phase 12):")
    print(f"    python src/graph/kuzu_projection.py")
    print()

    if not kuzu_ok:
        cprint(
            "  ⚠ Kùzu not available. Phase 12 (Kùzu projection) will not work.",
            Colors.YELLOW,
        )
    if not mcp_ok and mode in ("mcp", "all"):
        cprint(
            "  ⚠ MCP SDK not available. Phase 15 (MCP interface) will not work.",
            Colors.YELLOW,
        )


# ── Main Setup ────────────────────────────────────────────────────────────────

def setup_core() -> tuple:
    """Run core setup: Python version, stdlib modules, project dirs."""
    cprint("\n[1/5] Verifying Python environment...", Colors.BOLD)
    python_ok = check_python_version()

    cprint("\n[2/5] Verifying stdlib modules...", Colors.BOLD)
    stdlib_ok = check_stdlib_modules()

    cprint("\n[3/5] Creating project directories...", Colors.BOLD)
    dirs_ok = create_project_directories()

    # Core packages (currently zero, all stdlib)
    cprint("\n[4/5] Installing core packages...", Colors.BOLD)
    core_ok = install_packages(CORE_PACKAGES)

    cprint("\n[5/5] Verifying SQLite...", Colors.BOLD)
    sqlite_ok = verify_sqlite()

    return python_ok and stdlib_ok and dirs_ok and core_ok and sqlite_ok


def setup_kuvu() -> bool:
    """Install and verify Kùzu."""
    cprint("\n  Installing Kùzu...", Colors.BOLD)
    ok = install_packages(KUZU_PACKAGES)
    if ok:
        cprint("  Verifying Kùzu...", Colors.BOLD)
        ok = verify_kuvu()
    return ok


def setup_qdrant() -> bool:
    """Install and verify Qdrant client."""
    cprint("\n  Installing Qdrant client...", Colors.BOLD)
    ok = install_packages(QDRANT_PACKAGES)
    if ok:
        cprint("  Verifying Qdrant...", Colors.BOLD)
        ok = verify_qdrant()
    return ok


def setup_mcp() -> bool:
    """Install and verify MCP SDK."""
    cprint("\n  Installing MCP SDK...", Colors.BOLD)
    ok = install_packages(MCP_PACKAGES)
    if ok:
        cprint("  Verifying MCP SDK...", Colors.BOLD)
        ok = verify_mcp()
    return ok


def setup_git_hooks() -> bool:
    """Install and verify pre-commit."""
    cprint("\n  Installing pre-commit...", Colors.BOLD)
    ok = install_packages(GIT_HOOK_PACKAGES)
    if ok:
        cprint("  Verifying pre-commit...", Colors.BOLD)
        ok = verify_pre_commit()
    return ok


def main():
    parser = argparse.ArgumentParser(
        description="AIS-RTS setup — installs core and optional dependencies."
    )
    parser.add_argument(
        "--core-only",
        action="store_true",
        help="Only install core Python extraction/classification/validation packages (stdlib only)",
    )
    parser.add_argument(
        "--with-qdrant",
        action="store_true",
        help="Install with Qdrant vector search support",
    )
    parser.add_argument(
        "--with-mcp",
        action="store_true",
        help="Install with MCP server dependencies",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Install everything (core + Kùzu + Qdrant + MCP + git hooks)",
    )
    parser.add_argument(
        "--skip-kuvu",
        action="store_true",
        help="Skip Kùzu installation",
    )
    parser.add_argument(
        "--generate-requirements",
        action="store_true",
        help="Generate requirements.txt after installation",
    )

    args = parser.parse_args()

    print_banner()

    # Determine installation mode
    if args.all:
        mode = "all"
    elif args.with_qdrant:
        mode = "qdrant"
    elif args.with_mcp:
        mode = "mcp"
    elif args.core_only:
        mode = "core"
    else:
        mode = "default"  # core + Kùzu

    cprint(f"Mode: {mode}", Colors.CYAN)
    print()

    # ── Core Setup (always runs) ──────────────────────────────────────────
    cprint("=" * 58, Colors.BOLD)
    cprint("  STAGE 1: Core Setup", Colors.BOLD)
    cprint("=" * 58, Colors.BOLD)
    core_ok = setup_core()

    if not core_ok:
        cprint("\nCore setup failed. Cannot continue.", Colors.RED)
        sys.exit(1)

    # ── Kùzu Setup ────────────────────────────────────────────────────────
    kuzu_ok = False
    if args.core_only or args.skip_kuvu:
        cprint("\n  Skipping Kùzu (--core-only or --skip-kuvu)", Colors.YELLOW)
    else:
        cprint("\n" + "=" * 58, Colors.BOLD)
        cprint("  STAGE 2: Kùzu Graph Database", Colors.BOLD)
        cprint("=" * 58, Colors.BOLD)
        kuzu_ok = setup_kuvu()

    # ── Qdrant Setup (optional) ───────────────────────────────────────────
    qdrant_ok = False
    if mode in ("qdrant", "all"):
        cprint("\n" + "=" * 58, Colors.BOLD)
        cprint("  STAGE 3: Qdrant Vector Store (Optional)", Colors.BOLD)
        cprint("=" * 58, Colors.BOLD)
        qdrant_ok = setup_qdrant()

    # ── MCP Setup (optional) ──────────────────────────────────────────────
    mcp_ok = False
    if mode in ("mcp", "all"):
        cprint("\n" + "=" * 58, Colors.BOLD)
        cprint("  STAGE 4: MCP Server Dependencies (Optional)", Colors.BOLD)
        cprint("=" * 58, Colors.BOLD)
        mcp_ok = setup_mcp()

    # ── Git Hooks Setup (optional) ────────────────────────────────────────
    pre_commit_ok = False
    if mode == "all":
        cprint("\n" + "=" * 58, Colors.BOLD)
        cprint("  STAGE 5: Git Hook Integration (Optional)", Colors.BOLD)
        cprint("=" * 58, Colors.BOLD)
        pre_commit_ok = setup_git_hooks()

    # ── Generate requirements.txt ─────────────────────────────────────────
    if args.generate_requirements or mode == "all":
        packages_to_record = CORE_PACKAGES
        if not args.skip_kuvu:
            packages_to_record += KUZU_PACKAGES
        if mode in ("qdrant", "all"):
            packages_to_record += QDRANT_PACKAGES
        if mode in ("mcp", "all"):
            packages_to_record += MCP_PACKAGES
        if mode == "all":
            packages_to_record += GIT_HOOK_PACKAGES

        create_requirements_file(
            sorted(set(packages_to_record)),
            "requirements.txt",
        )

    # ── Summary ───────────────────────────────────────────────────────────
    print_summary(
        python_ok=True,  # verified in core
        stdlib_ok=core_ok,
        kuzu_ok=kuzu_ok,
        sqlite_ok=core_ok,
        qdrant_ok=qdrant_ok,
        mcp_ok=mcp_ok,
        pre_commit_ok=pre_commit_ok,
        mode=mode,
    )


def setuptools_setup():
    """Called by setuptools during pip install."""
    from setuptools import setup, find_packages

    setup(
        name="ais-rts",
        version="1.0.0",
        description="AI Scope Relationship Tracking System",
        long_description=Path("README.md").read_text(encoding="utf-8") if Path("README.md").exists() else "",
        long_description_content_type="text/markdown",
        author="Paul G.",
        python_requires=">=3.10",
        packages=find_packages(include=["src*", "scripts*", "hooks*"]),
        install_requires=[],
        extras_require={
            "graph": ["kuzu>=0.7.0"],
            "qdrant": ["qdrant-client>=1.9.0"],
            "mcp": ["mcp>=1.0.0", "httpx>=0.27.0"],
            "hooks": ["pre-commit>=3.0.0"],
            "dev": ["pytest>=7.0.0", "kuzu>=0.7.0", "mcp>=1.0.0"],
            "all": ["kuzu>=0.7.0", "qdrant-client>=1.9.0", "mcp>=1.0.0", "httpx>=0.27.0", "pre-commit>=3.0.0"],
        },
        entry_points={
            "console_scripts": [
                "ais-rts = src.cli.main:main",
            ],
        },
        classifiers=[
            "Development Status :: 4 - Beta",
            "Programming Language :: Python :: 3.10",
            "Programming Language :: Python :: 3.11",
            "Programming Language :: Python :: 3.12",
            "License :: OSI Approved :: MIT License",
        ],
    )


if __name__ == "__main__":
    # Distinguish between pip install (setuptools args) and manual setup
    import re
    setuptools_args = r"(egg_info|dist_info|bdist|sdist|develop|build|install|editable|--global-option|--build-option|clean)"
    is_setuptools = any(re.search(setuptools_args, str(a)) for a in sys.argv[1:])
    if is_setuptools:
        setuptools_setup()
    else:
        main()
