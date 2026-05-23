#!/usr/bin/env python3
# File: test_end_to_end.py
# Location: tests/
# Description: End-to-end regression tests for AIS-RTS pipeline.
#              Runs the full extraction pipeline against the sample_project_basic fixture
#              and verifies output counts match expected values.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import os
import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
FIXTURE_ROOT = PROJECT_ROOT / "tests" / "fixtures" / "sample_project_basic"
FIXTURE_DATA = FIXTURE_ROOT / "ais_data"
# Extractors currently hardcode output to project_root/data/extracted/
# regardless of --data-root. Tests verify the cwd-relative output.
FIXTURE_EXTRACTED = FIXTURE_ROOT / "data" / "extracted"
EXPECTED_SNAPSHOT = PROJECT_ROOT / "tests" / "fixtures" / "expected" / "sample_project_basic_expected.json"


def run_pipeline() -> bool:
    """Run the extraction pipeline on the fixture project.

    Runs from the fixture directory so extractors find source files and
    write to the fixture's own data/extracted/ directory.
    """
    script = PROJECT_ROOT / "scripts" / "run_all_extractors.py"
    
    # Critical fix: Add PYTHONPATH so subprocess can import our modules
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    
    result = subprocess.run(
        [sys.executable, str(script), "--data-root", "data",
         "--skip-derived", "--skip-validation", "--strict"],
        capture_output=True, 
        text=True, 
        cwd=FIXTURE_ROOT, 
        timeout=120,
        env=env,                    # ← This is the key addition
    )
    return result.returncode == 0


def test_pipeline_succeeds():
    """Pipeline should complete without errors."""
    assert run_pipeline(), "Extraction pipeline failed on fixture project"


def test_files_extracted():
    """files.json should contain 7 Python files (excluding __init__.py)."""
    path = FIXTURE_EXTRACTED / "files.json"
    assert path.exists(), f"{path} not found"
    
    data = json.loads(path.read_text(encoding="utf-8"))
    
    # Count only real Python files, exclude __init__.py
    py_files = [
        f for f in data 
        if f.get("extension") == ".py" and not f.get("path", "").endswith("__init__.py")
    ]
    
    assert len(py_files) == 7, f"Expected 7 Python files (excluding __init__), got {len(py_files)}"


def test_folders_extracted():
    """folders.json should contain at least 4 folders."""
    path = FIXTURE_EXTRACTED / "folders.json"
    assert path.exists(), f"{path} not found"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data) >= 4, f"Expected at least 4 folders, got {len(data)}"


def test_symbols_extracted():
    """symbols.json should contain symbols."""
    path = FIXTURE_EXTRACTED / "symbols.json"
    assert path.exists(), f"{path} not found"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data) >= 10, f"Expected at least 10 symbols, got {len(data)}"


def test_imports_extracted():
    """imports.json should contain imports."""
    path = FIXTURE_EXTRACTED / "imports.json"
    assert path.exists(), f"{path} not found"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data) >= 5, f"Expected at least 5 imports, got {len(data)}"


def test_endpoints_extracted():
    """endpoints.json should contain at least 4 endpoints."""
    path = FIXTURE_EXTRACTED / "endpoints.json"
    assert path.exists(), f"{path} not found"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data) >= 4, f"Expected at least 4 endpoints, got {len(data)}"


def test_config_keys_extracted():
    """config_keys.json should contain at least 3 config keys."""
    path = FIXTURE_EXTRACTED / "config_keys.json"
    assert path.exists(), f"{path} not found"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data) >= 3, f"Expected at least 3 config keys, got {len(data)}"


def test_data_entities_extracted():
    """data_entities.json should contain at least 1 entity."""
    path = FIXTURE_EXTRACTED / "data_entities.json"
    assert path.exists(), f"{path} not found"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data) >= 1, f"Expected at least 1 data entity, got {len(data)}"


def test_manifest_created():
    """project_manifest.json should exist and have required fields."""
    path = FIXTURE_EXTRACTED / "project_manifest.json"
    assert path.exists(), f"{path} not found"
    data = json.loads(path.read_text(encoding="utf-8"))
    required = ["project_name", "root_path", "primary_language", "scan_timestamp", "scan_version"]
    for field in required:
        assert field in data, f"Missing required field: {field}"


if __name__ == "__main__":
    # Run all tests and print results
    import traceback

    tests = [
        ("pipeline_succeeds", test_pipeline_succeeds),
        ("files_extracted", test_files_extracted),
        ("folders_extracted", test_folders_extracted),
        ("symbols_extracted", test_symbols_extracted),
        ("imports_extracted", test_imports_extracted),
        ("endpoints_extracted", test_endpoints_extracted),
        ("config_keys_extracted", test_config_keys_extracted),
        ("data_entities_extracted", test_data_entities_extracted),
        ("manifest_created", test_manifest_created),
    ]

    passed = 0
    failed = 0
    for name, func in tests:
        try:
            func()
            print(f"  ✅ {name}")
            passed += 1
        except Exception as e:
            print(f"  ❌ {name}: {e}")
            failed += 1

    print(f"\n{passed}/{len(tests)} tests passed")
    sys.exit(0 if failed == 0 else 1)