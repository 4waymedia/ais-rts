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
from typing import Optional


EXTRACTORS = [
    ("Project Manifest", "src.extractors.project_manifest_extractor", "Generates project_manifest.json"),
    ("File Discovery", "src.extractors.file_discovery_extractor", "Generates folders.json, files.json"),
    ("Python Symbols", "src.extractors.python_symbol_extractor", "Generates symbols.json"),
    ("Imports", "src.extractors.import_extractor", "Generates imports.json, external_dependencies.json"),
    ("Config Keys", "src.extractors.config_extractor", "Generates config_keys.json, config_usages.json"),
    ("Data Entities", "src.extractors.data_entity_extractor", "Generates data_entities.json, data_entity_usages.json"),
    ("Endpoints", "src.extractors.endpoint_extractor", "Generates endpoints.json, endpoint_bindings.json"),
]

CLASSIFIERS = [
    ("File Types", None, "Updates files.json with file_type"),
    ("Semantic Labels", None, "Generates semantic/*.json"),
]

VALIDATORS = [
    ("Contract Validation", "src.validation.contract_validator", "Validates all canonical contracts"),
]

DERIVED = [
    ("Derived Relationships", "src.graph.derived_relationship_generator", "Generates data/derived/*.json"),
]


def print_header(text: str) -> None:
    width = 60
    print(f"\n{'=' * width}")
    print(f"  {text}")
    print(f"{'=' * width}")


def run_module(module_path: Optional[str], data_root: str = "data", verbose: bool = False, strict: bool = False) -> bool:
    """Run a Python module and return success status."""
    if module_path is None:
        return True
    cmd = [sys.executable, "-m", module_path, "--data-root", data_root]
    if verbose:
        print(f"  Running: {' '.join(cmd)}")
    try:
        result = subprocess.run(cmd, capture_output=not verbose, text=True, timeout=60)
        if result.returncode != 0:
            error = result.stderr.strip() if result.stderr else "Unknown error"
            print(f"  FAILED: {error[:200]}")
            if strict:
                sys.exit(1)
            return False
        return True
    except subprocess.TimeoutExpired:
        print(f"  TIMED OUT (60s)")
        if strict:
            sys.exit(1)
        return False
    except FileNotFoundError:
        print(f"  Module not found: {module_path}")
        if strict:
            sys.exit(1)
        return False


def main():
    parser = argparse.ArgumentParser(description="Run all AIS-RTS extractors in order")
    parser.add_argument("--skip-validation", action="store_true", help="Skip contract validation step")
    parser.add_argument("--skip-derived", action="store_true", help="Skip derived relationship generation")
    parser.add_argument("--verbose", action="store_true", help="Show all output from extractors")
    parser.add_argument("--data-root", type=str, default="data", help="Path to data directory (default: data)")
    parser.add_argument("--strict", action="store_true", help="Fail immediately on any extractor error (exit code 1)")

    args = parser.parse_args()
    start_time = time.time()
    success_count = 0
    fail_count = 0
    timing: dict = {}

    print("=" * 60)
    print("  AIS-RTS — Run All Extractors")
    print(f"  Data root: {args.data_root}")
    print(f"  Started: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    stages = [
        ("STAGE 1: Extractors (Phases 1-7)", EXTRACTORS),
        ("STAGE 2: Classifiers (Phases 8-9)", CLASSIFIERS),
    ]

    if not args.skip_validation:
        stages.append(("STAGE 3: Contract Validation (Phase 10)", VALIDATORS))
    if not args.skip_derived:
        stages.append(("STAGE 4: Derived Relationships (Phase 11)", DERIVED))

    for stage_title, modules in stages:
        print_header(stage_title)
        for name, module, desc in modules:
            print(f"  [{name}] {desc}")
            t0 = time.time()
            ok = run_module(module, args.data_root, args.verbose, args.strict)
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