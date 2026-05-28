# AIS-RTS

<!--- Author: Paul G. | Viber: Claude Code | Reviewer: Paul & Grok | Tuner: Local LLM --->

**AI Scope Relationship Tracking System**

AIS-RTS is a codebase intelligence layer designed to eliminate project-level AI hallucination in software development. Its purpose is to stop AI agents from guessing function names, inventing classes, assuming parameters exist, or relying on imagined architecture.

AIS-RTS gives AI and developers a verified structural understanding of a real codebase before planning or code generation begins.

## Core Thesis

AI coding fails most often when the model starts from incomplete or imagined project context.

AIS-RTS solves this by transforming source files, symbols, imports, dependencies, configs, data entities, entrypoints, features, and workflows into a compact relationship-aware intelligence layer.

When a user says something like:

> “We need to change the login flow.”

AIS-RTS should not force the user to know where login lives. The system should resolve the request into an exact, verified scope map:

- the files involved
- the symbols involved
- the routes or entrypoints involved
- the dependencies involved
- the configs involved
- the database or data entities involved
- the likely impact areas
- the recommended review order
- the areas that should not be touched

The user brings intent. AIS-RTS returns scope.

## What AIS-RTS Does

AIS-RTS converts a repository from a pile of files into a navigable project intelligence system.

It answers questions like:

- What files are involved in this request?
- What classes, functions, or methods control this behavior?
- What depends on this file or symbol?
- What configs or environment variables influence this area?
- What data entities are read or written?
- What routes, CLI scripts, workers, or scheduled jobs enter this workflow?
- What is the smallest safe change surface?
- What should an AI agent inspect before editing?

## Anti-Hallucination Principle

AIS-RTS must reduce or eliminate project-level hallucination by ensuring that AI works from verified code facts whenever verification is possible.

Verified facts include:

- real file paths
- real symbols
- real signatures
- real imports
- real config keys
- real data entity references
- real entrypoints
- real dependency links

Inferred information must remain clearly labeled as inferred, derived, or AI-classified. It must never be presented as verified project truth.

## Guiding Principle

> Graph the meaning, not the exhaust.

AIS-RTS should not store every tiny detail of a codebase. It should store the relationships that improve scope selection, change safety, dependency understanding, feature mapping, and AI context compression.

## System Layers

AIS-RTS is organized around these layers:

1. **Extraction Layer** — collects structural facts from source files (Phases 1–7).
2. **Classification Layer** — rule-based file classification + semantic labeling (Phases 8–9).
3. **Validation Layer** — contract validation, required fields, cross-references (Phase 10).
4. **Canonical Metadata Layer** — durable JSON records as source of truth in `data/extracted/`, `data/semantic/`.
5. **Graph Projection Layer** — Kùzu graph database with 15 node tables, 14 relationship tables (Phase 12).
6. **Scope Query Layer** — intent→scope resolution via graph traversal (Phase 13).
7. **Progressive Initialization** — file/folder/request-driven incremental onboarding (Phase 14).
8. **MCP Interface** — 9 agent tools exposed through Model Context Protocol (Phase 15).

## Intent-to-Scope Engine

The most important product behavior is intent-to-scope resolution.

Example:

```txt
User: We need to change the login flow.
```

AIS-RTS should respond with a scope packet that identifies the login feature, relevant backend routes, frontend components, auth helpers, cookie/session logic, config keys, data entities, tests, dependency risks, and recommended read order.

The user should not need to remember where a feature lives. AIS-RTS should identify the project areas relevant to the topic and declare them with exact code references.

## Progressive Initialization

AIS-RTS supports incremental onboarding.

Users can start with:

- a full project scan
- a folder scan
- a file scan
- a natural-language request-driven scan

Project intelligence can grow from a single file, to a folder, to a subsystem, to a feature area, to the full project.

## Documentation Map

### For Users

| Guide | File |
|-------|------|
| Quick Start (5-minute setup) | `docs/16_quickstart.md` |
| Installation Guide | `docs/18_install_guide.md` |
| CLI Command Reference | `docs/17_cli_guide.md` |
| Dashboard Guide | `docs/19_dashboard_guide.md` |
| Semantic Search Guide | `docs/20_semantic_search_guide.md` |
| Test Projects (GitHub repos as fixtures) | `docs/24_test_projects_guide.md` |
| Production Deployment Guide | `docs/23_deployment_guide.md` |
| API Reference (MCP + CLI + Graph) | `docs/22_api_reference.md` |
| Troubleshooting | `docs/21_troubleshooting.md` |

### For Developers

Read these docs in order:

1. `docs/06_implementation_spec.md`
2. `docs/05_v1_entities_and_relationships.md`
3. `docs/04_canonical_json_contracts.md`
4. `docs/03_progressive_initialization.md`
5. `docs/08_intent_to_scope_engine.md`
6. `docs/07_agent_protocol.md`
7. `docs/02_v1_build_plan.md`
8. `docs/09_scope_response_examples.md`
9. `docs/11_tooling_and_integration_notes.md`
10. `docs/10_measurement_and_validation.md`
11. `docs/14_testing_guide.md`

AI coding agents should read `CLAUDE.md` before making changes.

## V1 Status

AIS-RTS V1 is focused on:

- Python-only static extraction
- canonical JSON contracts
- stable project/symbol/file/entity IDs
- rule-based file classification
- optional AI semantic classification
- Kùzu graph projection
- compact AI-ready scope responses
- request-driven scope lookup

V1 does not attempt full runtime tracing, full type inference, perfect framework resolution, or automatic code modification.

## Data Volume (V1 self-scan)

| Artifact | Count | File |
|----------|-------|------|
| Project | 1 | `project_manifest.json` |
| Folders | 15 | `folders.json` |
| Files | 48 | `files.json` |
| Symbols | 299 | `symbols.json` |
| Imports | 180 | `imports.json` |
| Config Keys | 10 | `config_keys.json` |
| Config Usages | 10 | `config_usages.json` |
| Data Entities | 97 | `data_entities.json` |
| Entity Usages | 313 | `data_entity_usages.json` |
| Endpoints | 12 | `endpoints.json` |
| Endpoint Bindings | 18 | `endpoint_bindings.json` |
| File Semantics | 31 | `file_semantics.json` |
| Symbol Semantics | 12 | `symbol_semantics.json` |
| Responsibilities | 6 | `responsibilities.json` |
| Features | 6 | `features.json` |
| Impact Relationships | 31 | `impact_relationships.json` |
| Scope Candidates | 31 | `scope_candidates.json` |

## Installation

### From GitHub (recommended)
```bash
# Clone the repo
git clone https://github.com/4waymedia/ais-rts.git
cd ais-rts

# Create and activate a virtual environment
python -m venv venv
source venv/bin/activate          # Linux/macOS
# .\venv\Scripts\Activate.ps1     # Windows PowerShell

# Install with all optional components
pip install -e ".[all]"
```

### Install extras selectively
```bash
pip install -e ".[graph]"      # Kùzu graph database
pip install -e ".[mcp]"        # MCP server interface
pip install -e ".[hooks]"      # Pre-commit hooks
pip install -e ".[dev]"        # Development + testing
pip install -e .               # Core only (stdlib — zero external deps)
```

### Direct install (no clone)
```bash
pip install git+https://github.com/4waymedia/ais-rts.git
```

### Verify
```bash
ais-rts --help
```

**Prerequisites:** Python 3.10+, Git, pip. For the dashboard: Node.js 18+.

---

## V1 Build Status (All 22 Phases Complete)

| Phase | Description | Status |
|-------|-------------|--------|
| 0 | Repository Setup | ✅ |
| 1–7 | Extraction (manifest, files, symbols, imports, configs, entities, endpoints) | ✅ |
| 8–9 | Classification (rule-based file types + semantic labeling) | ✅ |
| 10 | Contract Validation | ✅ |
| 11 | Derived Relationships | ✅ |
| 12 | Kùzu Graph Projection (15 node tables, 14 relationship tables) | ✅ |
| 13 | Scope Query Engine (intent → verified code scope) | ✅ |
| 14 | Progressive Initialization (file/folder/request-driven) | ✅ |
| 15 | MCP Interface (9 agent tools via FastMCP) | ✅ |
| 16 | Git/Hook Integration (pre-commit validation + impact analysis) | ✅ |
| 17 | Measurement Harness (session tracking + benchmarks) | ✅ |
| 18 | Fix + Test + Measure (hardening, 9 E2E tests, 20 unit tests) | ✅ |
| 19 | Test Infrastructure + CI Readiness | ✅ |
| 20 | Frontend Development (Next.js + TypeScript + Tailwind) | ✅ |
| 21 | Developer Onboarding, Packaging & Dashboard Readiness | ✅ |
| 22 | Incremental Extraction, Webhooks, Graph Visualization | ✅ |

📖 **New to AIS-RTS? Read the full setup guide:** [`docs/00_getting_started.md`](docs/00_getting_started.md)

### Quick Start (after installation)

```bash
# Self-scan demo (from inside the ais-rts directory)
ais-rts analyze && ais-rts project
ais-rts scope "refactor the scope engine" --verbose --format text

# Scan your own project
cd /path/to/your/project
ais-rts analyze --data-root .ais-rts/data
ais-rts project --data-root .ais-rts/data
ais-rts scope "change the login flow" --verbose

# Set up MCP server for AI agents
python -m src.mcp.ais_rts_server

# Start dashboard
ais-rts dashboard

# Test against any public GitHub repo
ais-rts test-projects add pytest-dev/iniconfig

# Monitoring + alerts
ais-rts alerts
ais-rts alerts --test
```

### Future Roadmap
- Tree-sitter multi-language extraction (JS, TS, Go, Rust)
- Vector embedding search for semantic scope resolution
- Docker + Docker Compose deployment
- CI/CD pipeline (GitHub Actions)
- Multi-environment configuration
- Production deployment guide + security hardening

## Short Positioning Statement

AIS-RTS is a source intelligence layer for AI coding agents. It generates compact, validated, freshness-aware project maps that let agents understand scope, relationships, and change impact without rereading the entire codebase.
