# -*- coding: utf-8 -*-
"""
Fixture loader utilities for AIS-RTS tests.
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Any, Optional


class FixtureLoader:
    """Load and manage test fixtures."""

    def __init__(self, base_path: str = None):
        self.base_path = Path(base_path) if base_path else Path(__file__).parent.parent / "fixtures"

    def get_fixture(self, phase: str, name: str = None) -> Path:
        """Get a fixture path by phase and optional name."""
        phase_path = self.base_path / phase
        if not phase_path.exists():
            raise FileNotFoundError(f"Fixture not found: {phase_path}")
        if name:
            return phase_path / name
        return phase_path

    def get_expected_output(self, phase: str, filename: str = "expected_output.json") -> Path:
        """Get expected output path for a phase."""
        expected_path = self.base_path.parent / "expected" / phase / filename
        if not expected_path.exists():
            raise FileNotFoundError(f"Expected output not found: {expected_path}")
        return expected_path

    def load_expected_output(self, phase: str, filename: str = "expected_output.json") -> List[Dict[str, Any]]:
        """Load expected output as JSON."""
        path = self.get_expected_output(phase, filename)
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    def load_fixture_config(self, phase: str, config_file: str = "config.json") -> Dict[str, Any]:
        """Load fixture configuration."""
        path = self.get_fixture(phase, config_file)
        if not path.exists():
            return {}
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)