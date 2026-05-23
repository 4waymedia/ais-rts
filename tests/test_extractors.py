#!/usr/bin/env python3
# File: test_extractors.py
# Location: tests/
# Description: Unit tests for individual extractors — manifest, symbols, imports, configs.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.extractors.project_manifest_extractor import ProjectManifestExtractor
from src.scope.scope_engine import classify_intent


def test_manifest_extraction():
    extractor = ProjectManifestExtractor("tests/fixtures/sample_project_basic")
    manifest = extractor.extract(project_name="test_fixture")
    assert manifest["project_name"] == "test_fixture"
    assert "root_path" in manifest
    assert "primary_language" in manifest
    assert "scan_timestamp" in manifest
    assert "scan_version" in manifest


def test_manifest_required_fields():
    extractor = ProjectManifestExtractor("tests/fixtures/sample_project_basic")
    manifest = extractor.extract(project_name="test")
    required = ["project_name", "root_path", "primary_language", "scan_timestamp", "scan_version",
                "included_paths", "excluded_paths"]
    for field in required:
        assert field in manifest, f"Missing: {field}"


def test_manifest_defaults():
    extractor = ProjectManifestExtractor(".")
    manifest = extractor.extract(project_name="defaults_test")
    assert manifest["primary_language"] == "python"
    assert manifest["included_paths"] == ["."]
    assert manifest["scan_version"] == "1.0.0"


def test_intent_classify_all_types():
    cases = {
        "refactor this": "modify_existing_feature",
        "add new feature": "add_feature",
        "fix the bug": "modify_existing_feature",
        "how does this work": "trace_behavior",
    }
    for text, expected in cases.items():
        intent = classify_intent(text)
        assert intent["type"] == expected, f"'{text}' -> {intent['type']}, expected {expected}"


def test_intent_returns_all_keys():
    intent = classify_intent("refactor the auth layer")
    required_keys = ["type", "confidence", "matched_features", "keywords", "entities",
                     "suggested_query_strategy"]
    for key in required_keys:
        assert key in intent, f"Missing key: {key}"


if __name__ == "__main__":
    tests = [
        ("manifest_extraction", test_manifest_extraction),
        ("manifest_required_fields", test_manifest_required_fields),
        ("manifest_defaults", test_manifest_defaults),
        ("intent_classify_all_types", test_intent_classify_all_types),
        ("intent_returns_all_keys", test_intent_returns_all_keys),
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