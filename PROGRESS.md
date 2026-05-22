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

### Phase 7 — Endpoint Extraction
- [ ] Detect entrypoints

### Phase 8 — Rule-Based Classification
- [ ] Classify file types using path/name rules

### Phase 9 — Semantic Classification
- [ ] Add semantic labels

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

