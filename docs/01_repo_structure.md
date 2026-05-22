# Repository Structure

## Purpose

This document describes the intended AIS-RTS repository structure.

The structure should keep extraction, contracts, graph projection, scope querying, validation, and CLI concerns separated.

## Proposed Structure

```txt
ais-rts/
├── README.md
├── CLAUDE.md
├── docs/
│   ├── implementation_spec.md
│   ├── v1_entities_and_relationships.md
│   ├── canonical_json_contracts.md
│   ├── progressive_initialization.md
│   ├── intent_to_scope_engine.md
│   ├── agent_protocol.md
│   ├── v1_build_plan.md
│   ├── scope_response_examples.md
│   ├── tooling_and_integration_notes.md
│   └── measurement_and_validation.md
├── src/
│   ├── extractors/
│   │   ├── python_extractor.py
│   │   ├── import_extractor.py
│   │   ├── config_extractor.py
│   │   ├── sql_entity_extractor.py
│   │   └── endpoint_extractor.py
│   ├── classifiers/
│   │   ├── file_classifier.py
│   │   ├── symbol_classifier.py
│   │   └── feature_classifier.py
│   ├── contracts/
│   │   ├── ids.py
│   │   ├── schemas.py
│   │   └── writers.py
│   ├── graph/
│   │   ├── kuzu_loader.py
│   │   └── query_engine.py
│   ├── scope/
│   │   ├── intent_parser.py
│   │   ├── scope_builder.py
│   │   └── ranking_engine.py
│   ├── validation/
│   │   ├── contract_validator.py
│   │   └── freshness_validator.py
│   ├── cli/
│   │   └── main.py
│   └── main.py
├── tests/
└── data/
    ├── extracted/
    ├── semantic/
    ├── derived/
    ├── scope/
    ├── validation/
    └── graph/
```

## Design Notes

- `src/extractors` should contain deterministic fact extraction.
- `src/classifiers` should contain rule and AI semantic classification.
- `src/contracts` should contain canonical JSON helpers and schema logic.
- `src/graph` should contain Kùzu projection and graph queries.
- `src/scope` should contain intent-to-scope logic.
- `src/validation` should contain contract and freshness validation.
- `src/cli` should expose user-facing commands.

## Data Directory

The data directory should reflect canonical layer separation:

```txt
data/extracted/   # facts
data/semantic/    # inferred meaning
data/derived/     # derived relationships
data/scope/       # AI-ready outputs
data/validation/  # validation reports
data/graph/       # Kùzu projection artifacts
```

## Final Summary

The repo should make layer boundaries obvious. A developer or AI agent should be able to tell where facts are extracted, where meaning is inferred, where relationships are derived, and where final scope responses are generated.
