#!/usr/bin/env python3
# File: test_scope_engine.py
# Location: tests/
# Description: Unit tests for the scope engine — intent classifier, entity extraction,
#              strategy routing, and scope resolver graph queries.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import sys
from pathlib import Path

# Add project root
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scope.scope_engine import classify_intent, extract_entities, _determine_strategy


# ── Intent Classification Tests ──────────────────────────────────────────

def test_intent_modify():
    intent = classify_intent("refactor the validation logic")
    assert intent["type"] == "modify_existing_feature", f"Expected modify, got {intent['type']}"
    assert intent["confidence"] > 0, "Confidence should be positive"


def test_intent_add():
    intent = classify_intent("add a new endpoint for user login")
    assert intent["type"] == "add_feature", f"Expected add_feature, got {intent['type']}"


def test_intent_fix():
    intent = classify_intent("there is a bug causing incorrect results")
    assert intent["type"] == "fix_bug", f"Expected fix_bug, got {intent['type']}"


def test_intent_trace():
    intent = classify_intent("how does the login flow work")
    assert intent["type"] == "trace_behavior", f"Expected trace_behavior, got {intent['type']}"


def test_intent_feature_matching():
    intent = classify_intent("change the authentication token handling")
    assert "authentication" in intent["matched_features"]
    assert "token" in intent["keywords"]


def test_intent_keywords_extracted():
    intent = classify_intent("refactor the validation layer in contract_validator")
    assert "validation" in intent["keywords"]
    assert len(intent["keywords"]) > 0


# ── Entity Extraction Tests ──────────────────────────────────────────────

def test_entity_file_paths():
    entities = extract_entities("fix src/scope/scope_engine.py and tests/test_end_to_end.py")
    assert "src/scope/scope_engine.py" in entities["file_paths"]
    assert "tests/test_end_to_end.py" in entities["file_paths"]


def test_entity_class_names():
    entities = extract_entities("refactor AuthService and UserService classes")
    assert "AuthService" in entities["class_names"]
    assert "UserService" in entities["class_names"]


def test_entity_config_keys():
    entities = extract_entities("update DATABASE_URL and API_KEY settings")
    assert "DATABASE_URL" in entities["config_keys"]
    assert "API_KEY" in entities["config_keys"]


def test_entity_no_matches():
    entities = extract_entities("improve performance")
    assert entities["file_paths"] == []
    assert entities["class_names"] == []
    assert entities["config_keys"] == []


# ── Strategy Routing Tests ───────────────────────────────────────────────

def test_strategy_file_lookup():
    entities = {"file_paths": ["src/scope/scope_engine.py"], "class_names": [], "config_keys": []}
    strategy = _determine_strategy("modify_existing_feature", entities)
    assert strategy == "file_lookup"


def test_strategy_symbol_search():
    entities = {"file_paths": [], "class_names": ["AuthService"], "config_keys": []}
    strategy = _determine_strategy("modify_existing_feature", entities)
    assert strategy == "symbol_search"


def test_strategy_feature_match():
    entities = {"file_paths": [], "class_names": [], "config_keys": []}
    strategy = _determine_strategy("modify_existing_feature", entities)
    assert strategy == "feature_match"


def test_strategy_broad_search():
    entities = {"file_paths": [], "class_names": [], "config_keys": []}
    strategy = _determine_strategy("trace_behavior", entities)
    assert strategy == "broad_search"


def test_strategy_fallback():
    entities = {"file_paths": [], "class_names": [], "config_keys": []}
    strategy = _determine_strategy("unknown_type", entities)
    assert strategy == "keyword_fallback"


# Note: ScopeResolver tests require a Kùzu graph. These are covered by
# the end-to-end tests in test_end_to_end.py which build and query
# the full graph from fixture data.


# ── Main ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    tests = [
        ("intent_modify", test_intent_modify),
        ("intent_add", test_intent_add),
        ("intent_fix", test_intent_fix),
        ("intent_trace", test_intent_trace),
        ("intent_feature_matching", test_intent_feature_matching),
        ("intent_keywords_extracted", test_intent_keywords_extracted),
        ("entity_file_paths", test_entity_file_paths),
        ("entity_class_names", test_entity_class_names),
        ("entity_config_keys", test_entity_config_keys),
        ("entity_no_matches", test_entity_no_matches),
        ("strategy_file_lookup", test_strategy_file_lookup),
        ("strategy_symbol_search", test_strategy_symbol_search),
        ("strategy_feature_match", test_strategy_feature_match),
        ("strategy_broad_search", test_strategy_broad_search),
        ("strategy_fallback", test_strategy_fallback),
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