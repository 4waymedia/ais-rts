# AIS-RTS Development Progress

## V1 Build Plan Status

### Phase 0 — Repository Setup
- [x] Create initial repo structure

### Phase 1 — Project Manifest
- [x] Build project manifest generation

### Phase 2 — File and Folder Discovery
- [x] Build deterministic file discovery

### Phase 3 — Python AST Symbol Extraction
- [x] Use Python `ast` to extract symbols

### Phase 4 — Import Extraction
- [x] Extract module imports and from-imports

### Phase 5 — Config Extraction
- [x] Detect config usage

### Phase 6 — Data Entity Extraction
- [x] Detect basic data entities
- [x] Add project_id to data_entity records (canonical contract §12)
- [x] Conform data_entity_usage records to canonical contract §13
- [x] Rename usage_id → entity_usage_id (prefix entuse_)
- [x] Add project_id, source_kind, source_id, source_path, usage_type, line_number to usage records

### Phase 7 — Endpoint Extraction
- [x] Detect entrypoints
- [x] Add project_id to endpoint records (canonical contract §16)
- [x] Use deterministic ep_ hash prefix for endpoint IDs
- [x] Extract function name from decorated def via look-ahead
- [x] Extract docstring descriptions from decorated functions
- [x] Pull project_id from project_manifest.json at runtime
- [x] Conform endpoint_bindings.json to canonical contract §17
- [x] Rename endpoint_usages.json → endpoint_bindings.json
- [x] Add project_id, target_kind, target_id, binding_type to binding records
- [x] Use deterministic epbind_ prefix for binding IDs

### Phase 8 — Rule-Based Classification
- [x] Classify file types using path/name rules
- [x] Rule set covers: test, route, cli, worker, model, schema, config, sql, prompt, component, helper, service, documentation
- [x] Path-based matching with confidence scoring and signals
- [x] Fallback extension-based classification for unknown types
- [x] Outputs to data/extracted/file_type_classifications.json
- [x] Copied to src/classifiers/file_classifier.py for proper project structure

### Phase 9 — Semantic Classification
- [x] Add semantic labels (responsibility, feature, importance, core-file status)
- [x] Output responsibilities.json conforming to contract §18
- [x] Output features.json conforming to contract §19
- [x] Output file_semantics.json conforming to contract §20
- [x] Output symbol_semantics.json conforming to contract §21
- [x] based on qualified names and symbol types
- [x] project_id auto-loaded from manifest
- [x] Move semantic classification logic from src/extractors/ to src/classifiers/

### Phase 10 — Contract Validation
- [ ] Validate canonical contracts

### Phase 11 — Derived Relationships
- [ ] Generate derived graph-neutral relationships

### Phase 12 — Kùzu Projection
- [ ] Load canonical records into Kùzu

### Phase 13 — Scope Query Builder
- [ ] Build the scope query engine

### Phase 14 — Progressive Initialization
- [ ] Support incremental onboarding

### Phase 15 — MCP Interface
- [ ] Expose AIS-RTS through an MCP-compatible tool interface

### Phase 16 — Git/Hook Integration
- [ ] Add tooling that makes AIS-RTS part of the development workflow

### Phase 17 — Measurement Harness
- [ ] Track whether AIS-RTS improves AI coding


├── README.md
├── CLAUDE.md
├── docs/
├── src/
│   ├── extractors/
│   ├── classifiers/
│   ├── contracts/
│   ├── graph/
│   ├── scope/
│   ├── validation/
│   └── cli/
├── tests/
└── data/
    ├── extracted/
    ├── semantic/
    ├── derived/
    ├── scope/
    └── graph/

