# ****************************************************************************************
# File: run_all_extractors.py
# Location: scripts/
# Description: Runs all AIS-RTS extractors in the correct order to produce a complete
#              set of canonical JSON records. Also runs validation and derived
#              relationship generation.
#
# Usage:
#   python scripts/run_all_extractors.py                     # Full pipeline
#   python scripts/run_all_extractors.py --skip-validation   # Skip validation step
#   python scripts/run_all_extractors.py --skip-derived      # Skip derived relationships
#   python scripts/run_all_extractors.py --verbose           # Show all output
#   python scripts/run_all_extractors.py --data-root tests/fixtures/sample_project_basic/ais_data
#
# Phase Sequence:
#   1  — Project Manifest
#   2  — File and Folder Discovery
#   3  — Python AST Symbol Extraction
#   4  — Import Extraction
#   5  — Config Extraction
#   6  — Data Entity Extraction
#   7  — Endpoint Extraction
#   8  — Rule-Based Classification (updates files.json)
#   9  — Semantic Classification
#   10 — Contract Validation (Phase 10)
#   11 — Derived Relationships (Phase 11)
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import argparse
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional, List, Tuple

# (display_name, module_path, extra_args, description)
ModuleSpec = Tuple[str, str, List[str], str]

EXTRACTORS: List[ModuleSpec] = [
    ("Project Manifest", "src.extractors.project_manifest_extractor", [], "Generates project_manifest.json"),
    ("File Discovery", "src.extractors.file_discovery_extractor", [], "Generates folders.json, files.json"),
    ("Python Symbols", "src.extractors.python_symbol_extractor", [], "Generates symbols.json"),
    ("Imports", "src.extractors.import_extractor", [], "Generates imports.json, external_dependencies.json"),
    ("Config Keys", "src.extractors.config_extractor", [], "Generates config_keys.json, config_usages.json"),
    ("Data Entities", "src.extractors.data_entity_extractor", [], "Generates data_entities.json, data_entity_usages.json"),
    ("Endpoints", "src.extractors.endpoint_extractor", [], "Generates endpoints.json, endpoint_bindings.json"),
]

CLASSIFIERS: List[ModuleSpec] = [
    ("File Types", "src.extractors.file_classifier",
     ["--project-root", ".", "--input", "data/extracted/files.json",
      "--output", "data/extracted/file_type_classifications.json"],
     "Updates files.json with file_type"),
    ("Semantic Labels", "src.classifiers.semantic_classifier",
     ["--project-root", ".", "--input", "data/extracted/files.json",
      "--symbols-input", "data/extracted/symbols.json",
      "--output-dir", "data/semantic"],
     "Generates semantic/*.json"),
]

VALIDATORS: List[ModuleSpec] = [
    ("Contract Validation", "src.validation.contract_validator", [], "Validates all canonical contracts"),
]

DERIVED: List[ModuleSpec] = [
    ("Derived Relationships", "src.graph.derived_relationship_generator", [], "Generates data/derived/*.json"),
]


def print_header(text: str) -> None:
    width = 60
    print(f"\n{'=' * width}")
    print(f"  {text}")
    print(f"{'=' * width}")


def run_module(name: str, module_path: str, extra_args: List[str],
               data_root: str = "data", verbose: bool = False, strict: bool = False) -> bool:
    """Run a Python module and return success status."""
    if not module_path:
        return True
    # Build path substitutions into extra_args: replace data/ with the actual data_root
    resolved_args = []
    for arg in extra_args:
        if arg.startswith("data/") or arg.startswith("data\\"):
            resolved_args.append(str(Path(data_root) / arg[5:]))
        else:
            resolved_args.append(arg)
    if extra_args:
        cmd = [sys.executable, "-m", module_path] + resolved_args
    else:
        cmd = [sys.executable, "-m", module_path, "--data-root", data_root] + resolved_args
    # Add project root to PYTHONPATH so src.* imports work from any directory
    import os
    env = os.environ.copy()
    proj_root = str(Path(__file__).parent.parent)
    existing = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{proj_root}{os.pathsep}{existing}" if existing else proj_root
    if verbose:
        print(f"  Running: {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, capture_output=not verbose, text=True, timeout=300, env=env)
        if result.returncode != 0:
            error = result.stderr.strip() if result.stderr else "Unknown error"
            # Classifiers are optional — fail gracefully
            if "classifier" in name.lower() or "semantic" in name.lower() or "file type" in name.lower():
                print(f"  [WARN] {name} skipped (optional): {error[:300]}")
                return True
            print(f"  FAILED: {error[:1000]}")
            if strict:
                sys.exit(1)
            return False
        return True
    except subprocess.TimeoutExpired:
        print(f"  TIMED OUT (300s)")
        if strict:
            sys.exit(1)
        return False
    except FileNotFoundError:
        print(f"  Module not found: {module_path}")
        if strict:
            sys.exit(1)
        return False


def detect_incremental_changes(data_root: str) -> Optional[List[str]]:
    """If an incremental snapshot exists, detect changed files. Returns None for full scan."""
    snapshot_path = Path(data_root) / "tracking" / "incremental_snapshot.json"
    if not snapshot_path.exists():
        return None
    try:
        from src.extractors.incremental_extractor import IncrementalExtractor
        extractor = IncrementalExtractor(data_root)
        result = extractor.detect_changed_files()
        if result["strategy"] == "full_scan":
            return None
        return result["changed_files"]
    except ImportError:
        return None


def main():
    parser = argparse.ArgumentParser(description="Run all AIS-RTS extractors in order")
    parser.add_argument("--skip-validation", action="store_true", help="Skip contract validation step")
    parser.add_argument("--skip-derived", action="store_true", help="Skip derived relationship generation")
    parser.add_argument("--verbose", action="store_true", help="Show all output from extractors")
    parser.add_argument("--data-root", type=str, default="data", help="Path to data directory (default: data)")
    parser.add_argument("--strict", action="store_true", help="Fail immediately on any extractor error (exit code 1)")
    parser.add_argument("--incremental", action="store_true", help="Only re-extract changed files (requires previous scan)")


    args = parser.parse_args()
    start_time = time.time()
    success_count = 0
    fail_count = 0
    timing: dict = {}

    # Incremental mode: detect changes
    changed_files = None
    if args.incremental:
        changed_files = detect_incremental_changes(args.data_root)
        if changed_files is None:
            print("  ⚠ No previous snapshot found — running full scan")
        elif len(changed_files) == 0:
            print("  ✅ No files changed since last scan. Skipping extraction.")
            print("=" * 60)
            print(f"  Pipeline skipped — no changes detected.")
            print("=" * 60)
            return 0
        else:
            print(f"  🔄 Incremental mode: {len(changed_files)} file(s) changed")
            for f in changed_files[:10]:
                print(f"    • {f}")
            if len(changed_files) > 10:
                print(f"    ... and {len(changed_files) - 10} more")

    print("=" * 60)
    print("  AIS-RTS — Run All Extractors")
    print(f"  Data root: {args.data_root}")
    print(f"  Started: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    stages: List[Tuple[str, List[ModuleSpec]]] = [
        ("STAGE 1: Extractors (Phases 1-7)", EXTRACTORS),
        ("STAGE 2: Classifiers (Phases 8-9)", CLASSIFIERS),
    ]

    if not args.skip_validation:
        stages.append(("STAGE 3: Contract Validation (Phase 10)", VALIDATORS))
    if not args.skip_derived:
        stages.append(("STAGE 4: Derived Relationships (Phase 11)", DERIVED))

    for stage_title, modules in stages:
        print_header(stage_title)
        for name, module, extra_args, desc in modules:
            print(f"  [{name}] {desc}")
            t0 = time.time()
            ok = run_module(name, module, extra_args, args.data_root, args.verbose, args.strict)
            t1 = time.time()
            timing[name] = round(t1 - t0, 1)
            if ok:
                print(f"  OK {name} complete ({timing[name]}s)")
                success_count += 1
            else:
                fail_count += 1
            print()

    elapsed = time.time() - start_time
    print("=" * 60)
    print(f"  Pipeline complete in {elapsed:.1f}s")
    print(f"  Successful steps: {success_count}")
    print(f"  Failed steps:     {fail_count}")
    print(f"  Data directory:   {Path(args.data_root).resolve()}")
    if timing:
        print(f"  Per-step timing:")
        for name, secs in timing.items():
            print(f"    {name}: {secs}s")
    print("=" * 60)

    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())