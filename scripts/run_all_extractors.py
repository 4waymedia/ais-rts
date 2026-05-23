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
# Created: 2026-05-22
# Updated: 2026-05-22
# ****************************************************************************************

import argparse
import subprocess
import sys
import time
from pathlib import Path


EXTRACTORS = [
    # (name, module_path, description)
    ("Project Manifest", "src.extractors.project_manifest_extractor", "Generates project_manifest.json"),
    ("File Discovery", "src.extractors.file_discovery_extractor", "Generates folders.json, files.json"),
    ("Python Symbols", "src.extractors.python_symbol_extractor", "Generates symbols.json"),
    ("Imports", "src.extractors.import_extractor", "Generates imports.json, external_dependencies.json"),
    ("Config Keys", "src.extractors.config_extractor", "Generates config_keys.json, config_usages.json"),
    ("Data Entities", "src.extractors.data_entity_extractor", "Generates data_entities.json, data_entity_usages.json"),
    ("Endpoints", "src.extractors.endpoint_extractor", "Generates endpoints.json, endpoint_bindings.json"),
]

CLASSIFIERS = [
    # file_classifier.py needs --project-root and --input
    ("File Types", None, "Updates files.json with file_type"),
    # semantic_classifier.py needs --input and --symbols-input
    ("Semantic Labels", None, "Generates semantic/*.json"),
]

VALIDATORS = [
    ("Contract Validation", "src.validation.contract_validator", "Validates all canonical contracts"),
]

DERIVED = [
    ("Derived Relationships", "src.graph.derived_relationship_generator", "Generates data/derived/*.json"),
]


def print_header(text: str) -> None:
    """Print a section header."""
    width = 60
    print(f"\n{'=' * width}")
    print(f"  {text}")
    print(f"{'=' * width}")


def run_module(module_path: str, verbose: bool = False) -> bool:
    """Run a Python module and return success status."""
    cmd = [sys.executable, "-m", module_path, "--data-root", "data"]
    if verbose:
        print(f"  Running: {' '.join(cmd)}")

    try:
        result = subprocess.run(
            cmd,
            capture_output=not verbose,
            text=True,
            timeout=60,
        )
        if result.returncode != 0:
            error = result.stderr.strip() if result.stderr else "Unknown error"
            print(f"  ✗ FAILED: {error[:200]}")
            return False
        return True
    except subprocess.TimeoutExpired:
        print(f"  ✗ TIMED OUT (60s)")
        return False
    except FileNotFoundError:
        print(f"  ✗ Module not found: {module_path}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="Run all AIS-RTS extractors in order"
    )
    parser.add_argument(
        "--skip-validation",
        action="store_true",
        help="Skip contract validation step",
    )
    parser.add_argument(
        "--skip-derived",
        action="store_true",
        help="Skip derived relationship generation",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show all output from extractors",
    )
    parser.add_argument(
        "--data-root",
        type=str,
        default="data",
        help="Path to data directory (default: data)",
    )

    args = parser.parse_args()
    start_time = time.time()
    success_count = 0
    fail_count = 0

    print("=" * 60)
    print("  AIS-RTS — Run All Extractors")
    print(f"  Data root: {args.data_root}")
    print(f"  Started: {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # ── Stage 1: Extractors ──────────────────────────────────────────────
    print_header("STAGE 1: Extractors (Phases 1–7)")
    for name, module, desc in EXTRACTORS:
        print(f"  [{name}] {desc}")
        ok = run_module(module, args.verbose)
        if ok:
            print(f"  ✓ {name} complete")
            success_count += 1
        else:
            fail_count += 1
        print()

    if fail_count > 0:
        print(f"  ⚠ {fail_count} extractor(s) failed. Continuing with available data...")
        print()

    # ── Stage 2: Classifiers ──────────────────────────────────────────────
    print_header("STAGE 2: Classifiers (Phases 8–9)")
    for name, module, desc in CLASSIFIERS:
        print(f"  [{name}] {desc}")
        ok = run_module(module, args.verbose)
        if ok:
            print(f"  ✓ {name} complete")
            success_count += 1
        else:
            fail_count += 1
        print()

    # ── Stage 3: Validation ──────────────────────────────────────────────
    if not args.skip_validation:
        print_header("STAGE 3: Contract Validation (Phase 10)")
        for name, module, desc in VALIDATORS:
            print(f"  [{name}] {desc}")
            ok = run_module(module, args.verbose)
            if ok:
                print(f"  ✓ {name} complete")
                success_count += 1
            else:
                fail_count += 1
            print()

    # ── Stage 4: Derived Relationships ────────────────────────────────────
    if not args.skip_derived:
        print_header("STAGE 4: Derived Relationships (Phase 11)")
        for name, module, desc in DERIVED:
            print(f"  [{name}] {desc}")
            ok = run_module(module, args.verbose)
            if ok:
                print(f"  ✓ {name} complete")
                success_count += 1
            else:
                fail_count += 1
            print()

    # ── Summary ──────────────────────────────────────────────────────────
    elapsed = time.time() - start_time
    print("=" * 60)
    print(f"  Pipeline complete in {elapsed:.1f}s")
    print(f"  Successful steps: {success_count}")
    print(f"  Failed steps:     {fail_count}")
    print(f"  Data directory:   {Path(args.data_root).resolve()}")
    print("=" * 60)

    return 0 if fail_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())