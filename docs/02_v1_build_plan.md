# V1 Build Plan

## Purpose

This document converts the AIS-RTS architecture into an implementation sequence.

V1 should stay narrow, practical, and testable.

## Metrics and how AIS-RTS improves them

* **total tokens used**
  AIS-RTS reduces token usage by generating a compact project map, similar in spirit to LSDF, so the AI does not need to load large amounts of raw code just to understand the repo. It also uses extracted relationships, semantic classification, and scoped file/symbol targeting so only the most relevant context is loaded for a request.

* **files opened**
  AIS-RTS reduces unnecessary file opening by resolving a request into a ranked set of likely relevant files, symbols, configs, and workflows before editing begins. Instead of browsing broadly, the AI can start from a tight working set.

* **unnecessary files opened**
  AIS-RTS lowers unnecessary file reads by using relationship-aware scope resolution, semantic classification, and dependency tracing to filter out files that are adjacent but not actually needed for the requested change. This helps prevent repo wandering.

* **time to first correct edit**
  AIS-RTS improves time to first correct edit by identifying the most likely change zones early: the files, symbols, routes, configs, or entities most directly connected to the request. This reduces time spent exploring, guessing, and validating the wrong areas.

* **correction turns**
  AIS-RTS reduces correction turns by grounding the AI in real project structure before changes begin. Through scope resolution, symbol lookup, dependency awareness, and edit-scope validation, the AI is more likely to make the right change on the first or second pass instead of needing repeated backtracking.

* **hallucinated names**
  AIS-RTS reduces hallucinated files, functions, classes, config keys, and entities by maintaining an extracted registry of actual project symbols and relationships. Instead of inventing likely names, the AI can resolve and reference verified code structures directly.

* **search/grep operations**
  AIS-RTS reduces repetitive search and grep usage by replacing blind textual hunting with structured lookup tools and a semantic source-map layer. The system can answer where relevant files, symbols, dependencies, and configs are located without repeatedly scanning the raw repo.

* **source-map lookups**
  AIS-RTS is expected to increase useful source-map lookups because those lookups are the efficient alternative to brute-force searching. As AIS-RTS matures, more context gathering should come from project intelligence queries rather than manual grep-style exploration.

* **context warning frequency**
  AIS-RTS improves context warning behavior by identifying when the AI is missing required scope before making an edit. For example, it can detect when a request likely depends on unread config files, related routes, upstream callers, or downstream impacts. This helps prevent false confidence and unsafe partial edits.

* **task completion in one session**
  AIS-RTS improves one-session task completion by combining compact context, scope resolution, ranked file targeting, grounded symbol lookup, and dependency-aware impact analysis. The goal is to help the AI understand enough of the correct scope up front that the task can be completed without repeated restart cycles or major replanning.

## V1 Target

AIS-RTS V1 should be able to:

- scan a Python repository
- discover folders and files
- extract classes, functions, methods, constants, imports, decorators, and line ranges
- detect basic config usage
- detect basic data entity usage
- classify file types
- write canonical JSON records
- validate canonical contracts
- derive basic relationships
- project records into Kùzu
- answer scope queries with compact JSON responses

## Phase 0 — Repository Setup

Create the initial repo structure:

```txt
ais-rts/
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
```

## Phase 1 — Project Manifest

Build project manifest generation.

Inputs:

- project name
- root path
- primary language
- included paths
- excluded paths
- scan timestamp
- scan version

Output:

```txt
data/extracted/project_manifest.json
```

## Phase 2 — File and Folder Discovery

Build deterministic file discovery.

Requirements:

- respect excluded paths
- normalize paths
- generate stable folder IDs
- generate stable file IDs
- calculate line counts
- calculate size
- calculate file hash
- identify language from extension

Outputs:

```txt
data/extracted/folders.json
data/extracted/files.json
```

## Phase 3 — Python AST Symbol Extraction

Use Python `ast` to extract:

- classes
- functions
- methods
- constants
- decorators
- signatures where possible
- start and end lines
- docstring summaries
- parent symbols

Output:

```txt
data/extracted/symbols.json
```

## Phase 4 — Import Extraction

Extract module imports and from-imports.

Requirements:

- preserve raw import text
- classify import type
- resolve internal files where possible
- classify unresolved imports
- classify external dependencies

Outputs:

```txt
data/extracted/imports.json
data/extracted/external_dependencies.json
data/extracted/dependency_usages.json
```

## Phase 5 — Config Extraction

Detect config usage with targeted patterns:

- `os.getenv(...)`
- `os.environ[...]`
- settings object access
- config loader calls
- known config file access
- Python constants used as config defaults

Outputs:

```txt
data/extracted/config_keys.json
data/extracted/config_usages.json
```

## Phase 6 — Data Entity Extraction

Detect basic data entities:

- SQL table mentions
- ORM model names where obvious
- queue table references
- JSON object names
- cache key names

Outputs:

```txt
data/extracted/data_entities.json
data/extracted/data_entity_usages.json
```

## Phase 7 — Endpoint Extraction

Detect entrypoints:

- FastAPI route decorators
- Flask route decorators
- CLI scripts
- worker jobs
- scheduled task entrypoints

Outputs:

```txt
data/extracted/endpoints.json
data/extracted/endpoint_bindings.json
```

## Phase 8 — Rule-Based Classification

Classify file types using path/name rules.

Examples:

- `/routes/` → `route`
- `/workers/` → `worker`
- `/cli/` → `cli`
- `config` in name → `config`
- `schema` in name → `schema`
- class ending in `Manager` → likely `service` or `orchestrator`

Update:

```txt
data/extracted/files.json
```

## Phase 9 — Semantic Classification

Add semantic labels.

Targets:

- file summary
- symbol summary
- responsibility labels
- feature ownership
- importance score
- core file flag

Outputs:

```txt
data/semantic/responsibilities.json
data/semantic/features.json
data/semantic/file_semantics.json
data/semantic/symbol_semantics.json
```

V1 may start with deterministic or manually seeded semantics before adding AI classification.

## Phase 10 — Contract Validation

Validate:

- required fields
- stable IDs
- enum values
- cross-references
- file existence
- layer separation

Output:

```txt
data/validation/latest_validation_report.json
```

## Phase 11 — Derived Relationships

Generate derived graph-neutral relationships:

- `DEPENDS_ON`
- `LIKELY_IMPACTS`
- resolved internal imports
- scope candidates

Outputs:

```txt
data/derived/resolved_dependencies.json
data/derived/impact_relationships.json
data/derived/scope_candidates.json
```

## Phase 12 — Kùzu Projection

Load canonical records into Kùzu.

Kùzu is not the source of truth. It is a graph projection for traversal-heavy queries.

Inputs:

- extracted JSON
- semantic JSON
- derived JSON

Output:

```txt
data/graph/
```

## Phase 13 — Scope Query Builder

Build the scope query engine.

Input:

```json
{
  "request_text": "We need to change the login flow."
}
```

Output:

```txt
data/scope/latest_scope_response.json
```

The scope response should include:

- matched features
- core files
- core symbols
- entrypoints
- config keys
- data entities
- dependencies
- likely impacts
- review order
- unknowns
- exclusions
- validation suggestions

## Phase 14 — Progressive Initialization

Support:

- full project scan
- folder scan
- file scan
- request-driven scan

Add controls:

- max files
- max symbols
- max relationships
- filesystem depth
- relationship depth
- max time
- max token estimate

## Phase 15 — MCP Interface

Expose AIS-RTS through an MCP-compatible tool interface.

Suggested tools:

- `resolve_scope`
- `scan_project`
- `scan_folder`
- `scan_file`
- `scan_request`
- `validate_contracts`
- `suggest_expansion`
- `get_file_context`
- `get_symbol_context`

## Phase 16 — Git/Hook Integration

Add tooling that makes AIS-RTS part of the development workflow.

Recommended commands:

```bash
ais-rts scan
ais-rts validate
ais-rts scope "change the login flow"
ais-rts install-hooks
ais-rts graph rebuild
```

Pre-commit hook should:

- detect changed files
- regenerate affected canonical records
- validate contracts
- update graph projection when needed
- force UTF-8 output
- avoid emoji output in CI/non-TTY mode unless explicitly enabled

## Phase 17 — Measurement Harness

Track whether AIS-RTS improves AI coding.

Metrics:

- total tokens used
- files opened
- unnecessary files opened
- time to first correct edit
- correction turns
- hallucinated names
- search/grep operations
- source-map lookups
- context warning frequency
- task completion in one session

## V1 Done Criteria

V1 is complete when AIS-RTS can:

1. Scan a small Python repository.
2. Extract core structural facts.
3. Write canonical JSON records.
4. Validate those records.
5. Project the records into Kùzu.
6. Accept a natural-language request.
7. Return a compact scope packet with exact code references.
8. Clearly distinguish verified facts from inferred or derived relationships.
