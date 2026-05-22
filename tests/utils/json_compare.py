# -*- coding: utf-8 -*-
"""
JSON comparison utilities for deterministic test assertions.
"""

import json
from typing import Any, Dict, List, Tuple


def normalize_json(obj: Any) -> Any:
    """
    Normalize JSON for comparison.
    - Sort keys
    - Normalize strings (remove trailing whitespace, normalize line endings)
    - Convert sets to sorted lists
    """
    if isinstance(obj, dict):
        return {k: normalize_json(v) for k, v in sorted(obj.items())}
    elif isinstance(obj, list):
        return [normalize_json(item) for item in obj]
    elif isinstance(obj, set):
        return sorted(obj)
    elif isinstance(obj, str):
        return obj.strip()
    else:
        return obj


def compare_json(actual: Any, expected: Any, path: str = "root") -> Tuple[bool, List[str]]:
    """
    Compare two JSON structures with detailed error reporting.
    
    Returns:
        Tuple of (is_equal, list of error messages)
    """
    actual_normalized = normalize_json(actual)
    expected_normalized = normalize_json(expected)
    
    if actual_normalized == expected_normalized:
        return True, []
    
    errors = []
    _compare_recursive(actual_normalized, expected_normalized, path, errors)
    return False, errors


def _compare_recursive(actual: Any, expected: Any, path: str, errors: List[str]):
    """Recursively compare JSON structures."""
    if isinstance(actual, dict) and isinstance(expected, dict):
        all_keys = set(actual.keys()) | set(expected.keys())
        for key in sorted(all_keys):
            key_path = f"{path}.{key}" if path else key
            if key not in actual:
                errors.append(f"Missing key in actual: {key_path}")
            elif key not in expected:
                errors.append(f"Missing key in expected: {key_path}")
            else:
                _compare_recursive(actual[key], expected[key], key_path, errors)
    elif isinstance(actual, list) and isinstance(expected, list):
        if len(actual) != len(expected):
            errors.append(f"Length mismatch at {path}: actual={len(actual)}, expected={len(expected)}")
        for i, (a, e) in enumerate(zip(actual, expected)):
            item_path = f"{path}[{i}]"
            _compare_recursive(a, e, item_path, errors)
    else:
        if actual != expected:
            errors.append(f"Value mismatch at {path}: actual={actual!r}, expected={expected!r}")