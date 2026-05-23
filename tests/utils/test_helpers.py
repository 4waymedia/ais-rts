#!/usr/bin/env python3
# File: test_helpers.py
# Location: tests/utils/
# Description: Shared test utilities for AIS-RTS — pipeline runner, cleanup, path resolution
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).parent.parent.parent


def get_pipeline_env() -> dict:
    """Return environment dict with PYTHONPATH set to the project root."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)
    return env


def run_pipeline_on_fixture(
    fixture_name: str,
    data_root: str = "data",
    strict: bool = True,
    timeout: int = 120,
) -> subprocess.CompletedProcess:
    """Run the full extraction pipeline on a fixture project.

    Args:
        fixture_name: Name of the fixture directory under tests/fixtures/
        data_root: Data root directory relative to fixture
        strict: Fail on any extractor error
        timeout: Maximum seconds for the pipeline

    Returns:
        CompletedProcess with returncode, stdout, stderr
    """
    fixture_root = PROJECT_ROOT / "tests" / "fixtures" / fixture_name
    script = PROJECT_ROOT / "scripts" / "run_all_extractors.py"

    if not fixture_root.exists():
        raise FileNotFoundError(f"Fixture not found: {fixture_root}")

    args = [
        sys.executable, str(script),
        "--data-root", data_root,
        "--skip-derived", "--skip-validation",
    ]
    if strict:
        args.append("--strict")

    return subprocess.run(
        args,
        capture_output=True, text=True,
        cwd=fixture_root, timeout=timeout,
        env=get_pipeline_env(),
    )


def load_extracted_json(fixture_name: str, filename: str) -> Optional[list]:
    """Load a JSON file from a fixture's data/extracted/ directory.

    Returns None if the file doesn't exist.
    """
    path = (
        PROJECT_ROOT / "tests" / "fixtures" / fixture_name
        / "data" / "extracted" / filename
    )
    if not path.exists():
        return None

    import json
    return json.loads(path.read_text(encoding="utf-8"))


def clean_fixture_data(fixture_name: str) -> None:
    """Remove extracted data and graph directories from a fixture."""
    fixture_root = PROJECT_ROOT / "tests" / "fixtures" / fixture_name
    for subdir in ["data", "ais_data"]:
        full = fixture_root / subdir
        if full.exists():
            shutil.rmtree(full)