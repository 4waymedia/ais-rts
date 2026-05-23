# AIS-RTS Development Progress

<!--- Author: Paul G. | Viber: Claude Code | Reviewer: Paul & Grok | Tuner: Local LLM --->

## V1 Build Plan Status

### Phase 0 — Development Environment and Repository Setup
- [x] Create initial repo structure
- [x] Build setup.py (4 install tiers: core, Kùzu, Qdrant/MCP, git hooks)
- [x] Build scripts/run_all_extractors.py (pipeline runner for Phases 1–11)
- [x] Build hooks/pre-commit.py (git hook template for commit-time validation)
- [x] Stdlib-only core extraction (zero external pip dependencies for Phases 1–10)
- [x] Kùzu as the only hard graph dependency (Phase 12)
- [x] Qdrant, MCP SDK, pre-commit as optional install tiers
- [x] setup.py verifies Python 3.10+, stdlib modules, SQLite
- [x] setup.py generates requirements.txt from installed packages
- [x] setup.py creates all project directories automatically

### Phase 1 — Project Manifest
- [x] Build project manifest extraction (project_name, root_path, primary_language, included/excluded paths, scan timestamp/version)
- [x] Fixed: removed debug print statement
- [x] Fixed: datetime.utcnow() → datetime.now(timezone.utc) (Python 3.12+ deprecation)
- [x] Fixed: removed unused hashlib import
- [x] Note: project_id synthesized by kuzu_projection.py from project_name (keeps extractor simple)

### Phase 2 — File and Folder Discovery
- [x] Build deterministic file discovery with stable SHA256-based IDs
- [x] Folder records: folder_id, path, name, parent_id
- [x] File records: file_id, path, name, extension, size_bytes, line_count, hash
- [x] Excluded path filtering (skips excluded dirs in-place during os.walk)
- [x] Output: data/extracted/folders.json (15 folders), data/extracted/files.json (48 files)

### Phase 3 — Python AST Symbol Extraction
- [x] Build AST visitor (SymbolVisitor) extracting classes, functions, methods, nested functions, module-level constants
- [x] Deterministic symbol IDs: sym_ prefix + SHA1 hash of file_id:qualified_name:type:line
- [x] Qualified name resolution through class/function nesting stacks
- [x] Rich function signatures with annotations, defaults, posonly, kwonly, vararg, kwarg
- [x] Entrypoint detection: main() functions and decorator-based CLI commands
- [x] 299 symbols extracted: 26 classes, 62 functions, 202 methods, 7 constants, 2 nested functions
- [x] Output: data/extracted/symbols.json

### Phase 4 — Import Extraction
- [x] Extract module-level imports (import, from-import) via AST
- [x] Classify into stdlib/internal/third_party using sys.stdlib_module_names + fallback set
- [x] Resolve relative imports (level>0) against source module positions
- [x] Match internal imports against module-to-file map for target_file_id resolution
- [x] Risk flags: wildcard_import, unresolved_internal_import
- [x] Output: data/extracted/imports.json (180 records), dependency_usages.json, external_dependencies.json

### Phase 5 — Config Extraction
- [x] Build ConfigVisitor — 8 detection patterns via AST traversal
- [x] Patterns: os.getenv(key), os.environ.get(key), os.environ[key], settings/config/cfg attribute/subscript access, ConfigLoader() method calls
- [x] Deterministic usage IDs: cfg_ prefix + SHA1 hash of file_id:path:key:access_type:line
- [x] Risk flags: optional_env_without_default, required_env_without_default
- [x] Mutation detection: env_set, env_delete, setdefault, Store/Del context
- [x] 10 unique config keys found, 10 usages detected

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
- [x] Build contract_validator.py in src/validation/
- [x] Validate required fields across all 17 contracts
- [x] Validate stable ID prefixes (proj_, fld_, file_, sym_, imp_, cfg_, de_, entuse_, dep_, depuse_, ep_, epbind_, resp_, feat_, filesem_, symsem_)
- [x] Validate enum values (file_type, symbol_type, source_kind, usage_type, endpoint_type, etc.)
- [x] Cross-reference validation (file_id, config_key_id, entity_id, endpoint_id, symbol_id)
- [x] Fix all data issues: missing fields, empty fields, wrong ID prefixes, broken cross-references
- [x] Output: data/validation/latest_validation_report.json
- [x] Build fix_data_issues.py for automated data repair

### Phase 11 — Derived Relationships
- [x] Generate derived graph-neutral relationships
- [x] Build derived_relationship_generator.py in src/graph/
- [x] Output resolved_dependencies.json (DEPENDS_ON links from internal imports)
- [x] Output impact_relationships.json (LIKELY_IMPACTS from shared entities/configs/entrypoints)
- [x] Output scope_candidates.json (intermediate ranking layer for scope queries)

### Phase 12 — Kùzu Projection
- [x] Design Kùzu schema (15 node tables, 14 relationship tables)
- [x] Build graph_schema.py — canonical-to-Kùzu field mapping registry
- [x] Build kuzu_projection.py — schema-driven projection engine
- [x] Fix Kùzu Cypher syntax (single MATCH with comma-separated patterns)
- [x] Fix relationship properties syntax (no comma before braces)
- [x] Handle project_manifest.json dict format (project_name → project_id)
- [x] Handle config_keys.json string list records
- [x] Derive ExternalDependency nodes from imports (top_level_package, external only)
- [x] Derive BELONGS_TO/CONTAINS from file path parent directories
- [x] Link files to responsibilities/features via file_semantics arrays
- [x] Populate graph: 1 Project, 15 Folders, 48 Files, 299 Symbols, 180 Imports, 10 ConfigKeys, 97 DataEntities, 12 Endpoints, 6 Responsibilities, 6 Features, 31 FileSemantics, 12 SymbolSemantics
- [x] 14 relationship tables populated: BELONGS_TO(48), CONTAINS(48), DEFINES(299), IMPORTS(180), USES_CONFIG(10), USES_ENTITY(342), BINDS_TO(18), HAS_RESPONSIBILITY(31), BELONGS_TO_FEATURE(31), HAS_SEMANTICS(31), SYMBOL_HAS_SEMANTICS(12), LIKELY_IMPACTS(31)

### Phase 13 — Scope Query Builder
- [x] Build intent classifier (natural language → intent type + features + keywords)
- [x] Build scope resolver (queries Kùzu graph for files, symbols, endpoints, configs, entities)
- [x] Build scope packet builder (assembles structured scope packets)
- [x] Verified against AIS-RTS self-graph (6 core files, 79 symbols, 8 endpoints, 26 entities)
- [x] Output: src/scope/scope_engine.py

### Phase 14 — Progressive Initialization
- [x] Build progressive_init.py — three scan modes: file, folder, request-driven
- [x] Relationship depth expansion (BFS through LIKELY_IMPACTS edges)
- [x] Filesystem depth support for folder scans
- [x] Guided expansion suggestions with priority ranking (high/medium/low)
- [x] File lookup by path property via Kùzu graph
- [x] Added path/name/extension/line_count/hash to File node schema

### Phase 15 — MCP Interface
- [x] Install MCP SDK (mcp 1.27.1)
- [x] Build ais_rts_server.py — 9 MCP tools
- [x] Tool 1: boot_context — Load project manifest, protocol rules, tool index
- [x] Tool 2: resolve_scope — Convert natural language into structured scope map
- [x] Tool 3: require_files — Return files agent must read before editing
- [x] Tool 4: validate_plan — Pre-edit checkpoint against resolved scope
- [x] Tool 5: validate_edit_scope — Pre-apply edit boundary check
- [x] Tool 6: lookup_symbol — Find functions, classes, configs, entities
- [x] Tool 7: explain_file — Compact semantic file summary
- [x] Tool 8: impact_analysis — Downstream impact identification
- [x] Tool 9: protocol_status — Verify workflow protocol compliance
- [x] Register in Cline MCP config (~/.continue/config.yaml)

### Phase 13+ — Scope Engine Enhancements (Grok Review Round 2)
- [x] Entity extraction: file paths, class names, config keys from NL requests
- [x] Strategy routing: file_lookup → symbol_search → feature_match → keyword_fallback
- [x] Ranked file retrieval with relevance scores (0.50–0.95)
- [x] CLI --verbose flag with intent breakdown and strategy routing display
- [x] CLI --format option (json, text, markdown)
- [x] CLI subprocess error handling and graph existence checks
- [x] Resolver caching via @lru_cache(maxsize=1)
- [x] Graceful degradation when Kùzu graph is missing
- [x] Query sanitization (escape single quotes, backslashes, reject null bytes)

### Phase 16 — Git/Hook Integration
- [x] Enhanced pre-commit hook: staged file detection + contract validation + Kùzu impact analysis + scope summary
- [x] Impact analysis on commit: queries LIKELY_IMPACTS edges from changed files
- [x] Scope prefix suggestion: auto-generates commit message scope (e.g., `[src/scope]`)
- [x] Strict mode: `AIS_RTS_STRICT=1` blocks commits on validation failure; default is advisory
- [x] CLI install/uninstall: `python src/cli/main.py install-hook` / `uninstall-hook`
- [x] Output: hooks/pre-commit.py

### Phase 17 — Measurement Harness
- [x] Build SessionTracker: records scope lookups, files opened, hallucinations, correction turns, validation results
- [x] Build MeasurementStore: persistent JSON store with AIS-RTS vs baseline aggregate summaries
- [x] Build 6 benchmark tasks against fixture project (add route, modify response, find config, add field, trace auth, refactor)
- [x] CLI: track (start session), benchmark (list tasks), summary (show aggregates)


### Phase 18 — Fix + Test + Measure (Hardening)
- [x] Fix run_all_extractors.py line 79 — pass --data-root argument to all subprocess modules
- [x] Add --strict mode (fail-fast on any extractor error, exit code 1)
- [x] Add per-extractor timing in pipeline summary
- [x] Handle None classifier modules gracefully (skip instead of crash)
- [x] Add `from typing import Optional` to support None module paths
- [x] Build end-to-end test file: tests/test_end_to_end.py (9 test cases)
- [x] Create expected snapshot: tests/fixtures/expected/sample_project_basic_expected.json

### Phase 19 — Test Infrastructure + CI Readiness
- [x] Create docs/14_testing_guide.md — comprehensive testing guide with examples
- [x] Fix tests/test_end_to_end.py — add PYTHONPATH to subprocess environment (Grok fix applied)
- [x] Create tests/utils/test_helpers.py — shared pipeline runner with PYTHONPATH helper
- [x] All 9 end-to-end tests pass (pipeline, files, folders, symbols, imports, endpoints, configs, entities, manifest)
- [x] Added docs/14_testing_guide.md to README Documentation Map
- [x] Create tests/test_requirements.txt — pytest + kuzu dependencies
- [x] Create tests/test_scope_engine.py — 15 unit tests (intent classifier, entity extraction, strategy routing)
- [x] Create tests/test_extractors.py — 5 unit tests (manifest extraction, defaults, intent integration)

### Phase 20 — Frontend Development (UI Layer)
- [x] Set up Next.js + TypeScript + Tailwind CSS project in `/frontend`
- [x] Navigation: Sidebar (Dashboard, Scope Explorer, Users, Settings) + Header
- [x] Layout: Responsive sidebar + header + main content area
- [x] Scope Explorer page: natural language query input + MCP proxy + results display
- [x] User Management page: table with email, role, status
- [x] API proxy: `/api/ais-rts/:path*` → `localhost:8000` via next.config.js rewrites
- [x] Utility library: `cn()` for Tailwind class merging
- [x] Dashboard page: multi-project monitoring (selector tabs, stat cards with proportional bars, overview table)
- [x] Phone-based auth: AuthProvider + login page (2-step phone → code verification)
- [x] AuthGuard: Route protection — redirects unauthenticated users to /login

### Phase 21 — Developer Onboarding, Packaging & Local Dashboard Readiness

#### 21A — Python Package Consolidation
- [x] Audit current repo structure (src/, scripts/, hooks/, tests/)
- [x] Create `pyproject.toml` (PEP 621 metadata + setuptools build backend)
- [x] Create `setup.cfg` (declarative setuptools config: extras, entry_points, classifiers)
- [x] Add package entrypoint: `ais-rts` → `src.cli.main:main`
- [x] Support `pip install -e .` (editable install verified working)
- [x] Support GitHub install (`pip install git+https://github.com/4waymedia/ais-rts.git`)
- [x] Remove hardcoded paths from setup.py dispatch logic

#### 21B — CLI Developer Experience
- [x] `ais-rts analyze` (was `scan` — runs full extraction pipeline)
- [x] `ais-rts scope` (natural language → scope packet)
- [x] `ais-rts init` (progressive initialization — file/folder/request modes)
- [x] `ais-rts project` (build/rebuild Kùzu graph)
- [x] `ais-rts status` (project health dashboard)
- [x] `ais-rts clean` (tiered cleanup per docs/15_cleanup_and_maintenance.md)
- [x] `ais-rts install-hook` / `ais-rts uninstall-hook`
- [ ] `ais-rts doctor` (validate environment)
- [ ] `ais-rts dashboard` (start local dashboard)
- [ ] `ais-rts search` (semantic search interface)

#### 21C — Project Initialization
- [ ] Create local `.ais-rts/` project folder
- [ ] Generate project config
- [ ] Store scan outputs under `.ais-rts/scans/`
- [ ] Store graph projection under `.ais-rts/graph/`
- [ ] Store semantic index under `.ais-rts/semantic/`
- [ ] Store logs under `.ais-rts/logs/`
- [ ] Add recommended `.gitignore` entries

#### 21D — Multi-Project Registry
- [ ] Create global project registry at `~/.ais-rts/projects.json`
- [ ] Register project on init
- [ ] Track last scan time
- [ ] Track scan status
- [ ] Allow dashboard project switching
- [ ] Allow CLI project listing

#### 21E — Local Dashboard
- [ ] Start dashboard from CLI
- [ ] Show active project summary
- [ ] Show scan status
- [ ] Show extracted files/symbols/imports/config/entities
- [ ] Show graph relationship counts
- [ ] Show semantic summaries
- [ ] Add project switcher
- [ ] Add search/debug panel

#### 21F — Semantic Search Test Interface
- [ ] Add dashboard search box
- [ ] Search active project
- [ ] Return files, symbols, routes, configs, and relationships
- [ ] Show confidence/relevance
- [ ] Show why each result matched
- [ ] Add “required files to read” output
- [ ] Connect this behavior to future MCP `resolve_scope`

#### 21G — Dependency Extras
- [ ] Define base package dependencies
- [ ] Define `[dashboard]` extras
- [ ] Define `[graph]` extras
- [ ] Define `[semantic]` extras
- [ ] Define `[dev]` extras
- [ ] Define `[all]` extras
- [ ] Keep default install lightweight

#### 21H — Developer Documentation
- [ ] Write quickstart
- [ ] Write install guide
- [ ] Write CLI guide
- [ ] Write dashboard guide
- [ ] Write semantic search guide
- [ ] Write troubleshooting guide
- [ ] Update README around download-to-usability flow

### Phase 22 — Post-Deployment Enhancements & Scaling
- [ ] Advanced monitoring & observability (Prometheus/Grafana or lightweight)
- [ ] Incremental extraction system + git webhook support
- [ ] Real-time frontend updates + graph visualization (React Flow / Cytoscape)
- [ ] Multi-repository support
- [ ] Backup & recovery strategy for graph database
- [ ] Full documentation + OpenAPI/Swagger docs

### Phase 23 — Deployment & Production Readiness
- [ ] Docker + Docker Compose setup (backend, frontend, kuzu)
- [ ] Multi-environment configuration (local/staging/production)
- [ ] CI/CD pipeline (GitHub Actions)
- [ ] Health check system (`/health` endpoint)
- [ ] Cron-based maintenance mode with automatic failover
- [ ] Automatic alerts on failure
- [ ] Production deployment guide (local vs cloud)
- [ ] Security hardening + monitoring
- [ ] Load testing + final performance tuning

### Future (Post-V1)
- [ ] Tree-sitter multi-language extraction (JS, TS, Go, Rust)
- [ ] Incremental extraction (only re-extract changed files)
- [ ] Web dashboard for graph visualization
- [ ] Multi-repository workspaces


├── README.md
├── CLAUDE.md
├── docs/
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── login/
│   │   │   ├── scope/
│   │   │   └── users/
│   │   ├── components/
│   │   └── lib/
│   ├── package.json
│   ├── tsconfig.json
│   └── tailwind.config.ts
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

