# AIS-RTS Testing Guide

## Purpose

Comprehensive guide for writing, running, and maintaining tests for AIS-RTS.
Covers unit tests, end-to-end pipeline tests against fixture projects,
snapshot-based regression testing, and how to add new fixture projects.

## Quick Start

```bash
# Install test dependencies
pip install pytest

# Run all tests
python tests/test_end_to_end.py

# Run extractor tests only
pytest tests/test_extractors.py -v

# Run scope engine tests
pytest tests/test_scope_engine.py -v
```

## Testing Philosophy

1. **Deterministic** — same results every run. No random IDs. Timestamps excluded.
2. **Fixture-based** — controlled projects with known expected outputs.
3. **Snapshot-driven** — expected snapshots in `tests/fixtures/expected/`.
4. **Isolated** — tests don't depend on the state of the main AIS-RTS project.

## Directory Structure

```
tests/
├── test_end_to_end.py              # Full pipeline regression tests
├── test_extractors.py              # Individual extractor unit tests
├── test_scope_engine.py            # Scope resolver + intent classifier tests
├── fixtures/
│   ├── sample_project_basic/       # 9-file FastAPI fixture
│   │   ├── app/
│   │   │   ├── __init__.py
│   │   │   ├── config.py
│   │   │   ├── main.py
│   │   │   ├── models/__init__.py
│   │   │   ├── models/user.py
│   │   │   ├── routes/__init__.py
│   │   │   ├── routes/auth.py
│   │   │   ├── routes/users.py
│   │   │   ├── services/__init__.py
│   │   │   ├── services/auth_service.py
│   │   │   └── services/user_service.py
│   │   ├── .env.example
│   │   └── requirements.txt
│   └── expected/
│       └── sample_project_basic_expected.json
└── utils/
    └── test_helpers.py             # Shared pipeline runner, clean helpers

## How to Run Tests

### End-to-End Tests

```bash
# Run all 9 end-to-end tests
python tests/test_end_to_end.py

# Run a specific test
python -c "from tests.test_end_to_end import test_files_extracted; test_files_extracted()"

# Run with verbose output
python -c "
import subprocess, sys
sys.path.insert(0, '.')
from tests.test_end_to_end import run_pipeline, FIXTURE_ROOT
result = subprocess.run(
    [sys.executable, 'scripts/run_all_extractors.py', '--data-root', 'data'],
    cwd=FIXTURE_ROOT, capture_output=False, text=True
)
"
```

### Individual Extractor Tests

```python
# tests/test_extractors.py
import pytest
from src.extractors.project_manifest_extractor import ProjectManifestExtractor

def test_manifest_extraction():
    extractor = ProjectManifestExtractor("tests/fixtures/sample_project_basic")
    manifest = extractor.extract(project_name="test_fixture")
    assert manifest["project_name"] == "test_fixture"
    assert "root_path" in manifest
    assert "scan_timestamp" in manifest
```

### Scope Engine Tests

```python
# tests/test_scope_engine.py
from src.scope.scope_engine import classify_intent, extract_entities

def test_intent_classification_modify():
    intent = classify_intent("refactor the validation logic")
    assert intent["type"] == "modify_existing_feature"
    assert intent["confidence"] > 0

def test_intent_classification_add():
    intent = classify_intent("add a new endpoint for login")
    assert intent["type"] == "add_feature"
    assert "api_routes" in intent["matched_features"]

def test_entity_extraction():
    entities = extract_entities("fix the bug in src/scope/scope_engine.py AuthService API_KEY")
    assert "src/scope/scope_engine.py" in entities["file_paths"]
    assert "AuthService" in entities["class_names"]
    assert "API_KEY" in entities["config_keys"]

def test_strategy_routing():
    intent = classify_intent("change src/validation/contract_validator.py")
    assert intent["suggested_query_strategy"] == "file_lookup"

def test_strategy_fallback():
    intent = classify_intent("improve things")
    assert intent["suggested_query_strategy"] == "keyword_fallback"
```

## Expected Test Results

### sample_project_basic fixture (9 source files)

| Test | Assertion | Expected |
|------|-----------|----------|
| `test_pipeline_succeeds` | Pipeline exit code | 0 |
| `test_files_extracted` | Python files in files.json | 7 |
| `test_folders_extracted` | Folders in folders.json | ≥4 |
| `test_symbols_extracted` | Symbols in symbols.json | ≥10 |
| `test_imports_extracted` | Imports in imports.json | ≥5 |
| `test_endpoints_extracted` | Endpoints in endpoints.json | ≥4 |
| `test_config_keys_extracted` | Config keys | ≥3 |
| `test_data_entities_extracted` | Data entities | ≥1 |
| `test_manifest_created` | Required manifest fields | present |

## Adding New Tests

### Adding a New Fixture Project

1. Create directory: `tests/fixtures/your_project/`
2. Add source files with known structure
3. Create expected snapshot: `tests/fixtures/expected/your_project_expected.json`
4. Add test function in `tests/test_end_to_end.py`

### Snapshot Format

```json
{
  "project": "sample_project_basic",
  "source_files": 9,
  "nodes": {
    "Project": 1,
    "Folder": 4,
    "File": 7
  },
  "relationships": {
    "BELONGS_TO": 7,
    "CONTAINS": 7
  }
}
```

### Adding a New Test Case

```python
def test_your_feature():
    """Test description here."""
    path = FIXTURE_EXTRACTED / "your_file.json"
    assert path.exists(), f"{path} not found"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert len(data) >= EXPECTED_COUNT, f"Expected ≥{EXPECTED_COUNT}, got {len(data)}"
```

## Test Infrastructure Requirements

### Python Dependencies

```bash
# tests/test_requirements.txt
pytest>=7.0.0
kuzu>=0.3.0  # Required for graph-based scope tests
```

### Environment Setup

Tests currently require running from the project root with `PYTHONPATH` set:

```bash
export PYTHONPATH=.
python tests/test_end_to_end.py
```

## Troubleshooting

| Issue | Solution |
|-------|----------|
| `ModuleNotFoundError: No module named 'src'` | Set `PYTHONPATH=.` or run from project root |
| Pipeline timing out | Increase `timeout` in `run_pipeline()` |
| Expected count mismatch | Run pipeline on fixture manually and update snapshot |
| File not found | Check `FIXTURE_EXTRACTED` path — extractors write to `<cwd>/data/extracted/` |

## Caveats

- **Extractors hardcode output path**: Extractors save to `<project_root>/data/extracted/` regardless of `--data-root`. This means tests must run the pipeline with the fixture directory as the `cwd`. A future improvement would have extractors respect `--data-root` for the output directory.
- **Classifier modules not yet wired**: The `CLASSIFIERS` list in `run_all_extractors.py` has `None` module paths. These are skipped gracefully.
- **Timestamp fields vary**: `scan_timestamp` and similar fields will differ on each run. Tests should not assert exact timestamp values.