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
- [x] `ais-rts doctor` (validate environment)
- [x] `ais-rts dashboard` (start local dashboard via Next.js frontend on port 3000)
- [x] `ais-rts search` (semantic search — resolves scope from NL query)

#### 21C — Project Initialization
- [x] Create local `.ais-rts/` project folder with subdirectories
- [x] Generate project config (project_config.json)
- [x] Store scan outputs under `.ais-rts/scans/`
- [x] Store graph projection under `.ais-rts/graph/`
- [x] Store semantic index under `.ais-rts/semantic/`
- [x] Store logs under `.ais-rts/logs/`
- [x] Add recommended `.gitignore` entries for `.ais-rts/`
- [x] Support `--force` to overwrite existing workspace

#### 21D — Multi-Project Registry
- [x] Create global project registry at `~/.ais-rts/projects.json`
- [x] Register project (`register_project`) with scan status tracking
- [x] Track last scan time and scan count
- [x] Track scan status (not_scanned / scanning / completed / failed)
- [x] Allow CLI project listing (`ais-rts projects list`)
- [x] Allow CLI project registration (`ais-rts projects register --root ...`)

#### 21E — Local Dashboard
- [x] Start dashboard from CLI (`ais-rts dashboard`)
- [x] Show multi-project monitoring dashboard (Next.js frontend on port 3000)
- [x] Project selector tabs with status indicators
- [x] Show extracted files/symbols/endpoints/entities per project
- [x] "All Projects" overview table with status, file counts, last scan
- [x] Show graph relationship counts (BELONGS_TO, CONTAINS, DEFINES, IMPORTS, etc.)
- [x] Show semantic summaries (project description, features, responsibilities tags)
- [x] Add search/debug panel (Terminal-style query input with JSON response display)

#### 21F — Semantic Search Test Interface
- [x] Add CLI search command (`ais-rts search "query"`)
- [x] Resolve scope from natural language query via Kùzu graph
- [x] Return files with features and responsibilities
- [x] Show confidence/relevance
- [ ] Add "required files to read" output

#### 21G — Dependency Extras
- [x] Define base package dependencies (zero — stdlib-only core)
- [x] Define `[graph]` extras (kuzu≥0.7.0)
- [x] Define `[qdrant]` extras (qdrant-client≥1.9.0)
- [x] Define `[mcp]` extras (mcp≥1.0.0, httpx≥0.27.0)
- [x] Define `[hooks]` extras (pre-commit≥3.0.0)
- [x] Define `[dev]` extras (pytest, kuzu, mcp)
- [x] Define `[all]` extras (all above combined)

#### 21H — Developer Documentation
- [x] Write quickstart (docs/16_quickstart.md)
- [x] Write CLI guide (docs/17_cli_guide.md)
- [x] Write install guide (docs/18_install_guide.md)
- [x] Write dashboard guide (docs/19_dashboard_guide.md)
- [x] Write semantic search guide (docs/20_semantic_search_guide.md)
- [x] Write troubleshooting guide (docs/21_troubleshooting.md)

### Phase 22 — Post-Deployment Enhancements & Scaling
- [x] Lightweight health monitoring (pipeline metrics, freshness checks, error tracking)
- [x] Incremental extraction system + git webhook support
  - [x] `src/extractors/incremental_extractor.py` — git diff + hash comparison change detection
  - [x] Detects new, modified, deleted, and renamed files (separate categories)
  - [x] Supports unstaged, staged, untracked, and committed git changes
  - [x] Excludes build/dependency/generated directories (.venv, __pycache__, node_modules, etc.)
  - [x] Corruption-resistant snapshot with atomic writes and recovery
  - [x] `scripts/run_all_extractors.py --incremental` flag
  - [x] `src/webhook/server.py` — HTTP webhook server for GitHub/GitLab/Bitbucket
  - [x] Per-provider signature/token verification (GitHub HMAC, GitLab token, Bitbucket HMAC)
  - [x] Provider-specific payload parsing with `is_relevant_project_file()` filter
  - [x] Thread-safe pipeline concurrency with proper lock ordering
  - [x] Manual trigger endpoint with Bearer auth
  - [x] CLI: `ais-rts webhook` (start server), `ais-rts webhook --trigger` (sync pipeline)
  - [x] Default bind to 127.0.0.1 with security warnings for public binding
- [x] Real-time frontend updates + graph visualization (Cytoscape.js)
  - [x] `frontend/src/components/GraphViewer.tsx` — interactive graph visualization
  - [x] Node types color-coded: File (blue/rect), Symbol (green/circle), Config (violet/diamond), Entity (red/triangle), Endpoint (pink/pentagon)
  - [x] Edge types styled: DEFINES (blue), LIKELY_IMPACTS (red dashed), IMPORTS (amber)
  - [x] `frontend/src/app/api/ais-rts/graph/route.ts` — Kùzu graph data API endpoint
  - [x] Graceful fallback when Kùzu is not installed or graph is empty
  - [x] Sidebar nav: "Graph Viewer" link with GitBranch icon
  - [x] `frontend/src/app/graph/page.tsx` — dedicated graph page
  - [x] Auto-refresh toggle (10s polling) with green spinner indicator
  - [x] Node click: shows selected node details (type, label, ID, subtype)
  - [x] Legend panel with node shapes, colors, and edge styles
  - [x] Dashboard auto-refresh polling status display
- [x] Multi-repository support (`ais-rts projects scan-all`, `ais-rts projects stats`, global registry at `~/.ais-rts/projects.json`)
- [x] Backup & recovery CLI (`ais-rts backup create/list/restore`)
- [x] Full documentation: API reference (docs/22_api_reference.md) — all 9 MCP tools, CLI reference, Kùzu Cypher queries, planned OpenAPI/Swagger

### Phase 23 — Deployment & Production Readiness
- [x] Docker + Docker Compose setup (backend, frontend, kuzu)
  - [x] `Dockerfile` — multi-stage Python 3.12-slim backend image
  - [x] `frontend/Dockerfile` — multi-stage Node 20-alpine frontend image (Next.js standalone)
  - [x] `docker-compose.yml` — 4 services: backend, frontend, webhook (profile), health-monitor (profile)
  - [x] Data persistence via Docker volume (`ais_rts_data`)
  - [x] Auto-builds Kùzu graph on first startup
- [x] Multi-environment configuration
  - [x] `.env.example` — template with all configurable variables
  - [x] `AIS_RTS_ENV` support (production/staging/local)
- [x] CI/CD pipeline (GitHub Actions)
  - [x] `.github/workflows/ci.yml` — 3 jobs: backend-tests (Python 3.10/3.11/3.12), frontend-tests (tsc + lint), docker-build
  - [x] Runs on push to main/develop and PRs
  - [x] Docker Buildx with GitHub Actions cache
- [x] Health check system
  - [x] `src/cli/deploy.py` — `/health`, `/ready`, `/live` HTTP endpoints
  - [x] Docker HEALTHCHECK directives on all services
  - [x] Health monitor service (cron every 6h) in docker-compose
- [x] Automatic alerts on failure
  - [x] `src/cli/alerts.py` — webhook alerts for pipeline failures + graph staleness (Slack/Discord)
  - [x] CLI: `ais-rts alerts`, `ais-rts alerts --test`
  - [x] Docker health-monitor runs `python -m src.cli.alerts check` every 6h
  - [x] Cooldown-based deduplication (prevents alert storms)
- [x] Production deployment guide
  - [x] `docs/23_deployment_guide.md` — full guide with architecture diagram, Docker Compose, health checks, security checklist, monitoring, backup/restore, upgrading
- [x] Security hardening (env secrets, webhook auth, bind recommendations)
- [x] Load testing + final performance tuning
  - [x] `scripts/benchmark_load.py` — extraction, incremental extraction, graph projection, scope resolution, health check benchmarks
  - [x] `--quick` mode for 30s smoke test, configurable `--scopes N`
  - [x] Results saved to `data/tracking/benchmarks/`

### Phase 24 — GitHub Repos as Test Projects
- [x] `src/cli/test_projects.py` — clone real GitHub repos as AIS-RTS test fixtures
  - [x] `add` — clone (shallow depth=1 default), scan, build graph, register
  - [x] `list` — show all test projects with source URL, commit SHA, scan status
  - [x] `remove` — delete clone + unregister
  - [x] `update` — git pull + re-scan incremental
  - [x] `update-all` — update all registered test projects
  - [x] GitHub metadata stored in `~/.ais-rts/projects.json` (source_url, source_type, commit_sha, repo_full_name)
  - [x] Handles: already-cloned, private repos, non-Python repos, shallow clone fallback
  - [x] Warning for >500 Python file repos
- [x] CLI registration in `ais-rts` (`main.py` inline subparsers)
- [x] `.gitignore` — `tests/fixtures/*` ignored except sample_project_basic + expected
- [x] Dashboard: test projects appear automatically in multi-project table (source_type=github)

### Phase 25 — Graph Architecture Refactor
*(See docs/25_graph_architecture_refactor.md for full plan)*

**Core Problem:** The Kùzu graph projection (`kuzu_projection.py`) and the graph API (`route.ts`) did not share a reliable contract — mismatched table names, relationship types, and DB paths. `LIKELY_IMPACTS` edge explosion (millions of weak inferred edges) destroyed projection performance.

**Design Principle (Going Forward):** AIS-RTS should store facts, not guesses. Impact analysis should be computed at query time via bounded traversal over factual edges.

#### Sprint 1 — Graph Contract Repair (COMPLETE)
- [x] Create `src/graph/graph_registry.py` — canonical single source of truth for 15 node types and 14 relationship types
- [x] Remove `LIKELY_IMPACTS` from `graph_schema.py` `REL_SCHEMAS`
- [x] Remove `LIKELY_IMPACTS` from `kuzu_projection.py` `REL_TABLES` (retained for `--graph-mode full` only)
- [x] Import `NODE_TYPES`, `RELATIONSHIP_TYPES`, `DEFAULT_DB_PATH` from registry in `kuzu_projection.py`
- [x] Fix `route.ts` bugs:
  - [x] Correct DB path: `data/graph/ais_rts.kuzudb` → `.ais-rts/data/graph/graph.kuzudb`
  - [x] Replace hardcoded 13-name rel skip list with canonical `RELATIONSHIP_TYPES`
  - [x] Query ALL 14 relationship types (was only 4: BelongsTo, Defines, Imports, LikelyImpacts)
  - [x] Fix `${limit}` template literal nesting bug in embedded Python string
  - [x] Add `os.path.exists()` check before connecting to DB
  - [x] Extract reusable `runPythonScript()` helper
  - [x] Add `db_not_found` error handling
- [x] Create `frontend/src/app/api/ais-rts/graph/health/route.ts` — health endpoint (`GET /api/ais-rts/graph/health`)
  - [x] Cross-checks expected tables against actual Kùzu tables
  - [x] Returns node/rel counts, missing_expected_tables, unexpected_tables
- [x] Inline canonical registry constants in TypeScript (mirrors Python `graph_registry.py`)

#### Sprint 2 — Bounded Traversal (COMPLETE)
**Goal:** Add query-time impact analysis using existing factual edges. Replace massive stored `LIKELY_IMPACTS` with computed, explainable traversal results.
- [x] Create `src/scope/traversal.py` — bounded BFS traversal engine with hard controls
- [x] Implement traversal controls:
  - [x] `max_depth` — limit traversal depth (default: 3)
  - [x] `max_nodes` — limit total visited nodes (default: 150)
  - [x] `visited_set` — cycle detection and prevention via BFS visited set
  - [x] `edge_type_allowlist` — only traverse allowed edge types (default: 8 types)
  - [x] `stop_conditions` — halt at external_dependency, vendor, node_modules, .venv, etc.
- [x] Support traversal directions: forward, reverse, both
- [x] Return explainable `TraversalPath` objects with source → intermediate → target chains
- [x] `traversal_to_impact_candidates()` — ranked, explainable LIKELY_IMPACTS replacement
- [x] Expose as API endpoint: `GET /api/ais-rts/traverse?seed=...&depth=3&impact=true`
- [x] Default edge allowlist: DEFINES, IMPORTS, USES_CONFIG, USES_ENTITY, BINDS_TO, DEPENDS_ON_FILE
- [x] Expanded allowlist option (`--expanded` / `?expanded=true`): adds DEPENDS_ON_PKG, HAS_SEMANTICS, SYMBOL_HAS_SEMANTICS, BELONGS_TO, CONTAINS
- [x] Confidence scoring: forward edges 1.0, reverse 0.85, degrading with depth
- [x] CLI: `python -m src.scope.traversal --seed file_xxx --impact`
- [x] Stop conditions: per-node-type (ExternalDependency, semantics) and per-path-pattern

#### Sprint 3 — Actual Usage Edges (CALLS COMPLETE)
**Goal:** Add fine-grained edges (CALLS, INSTANTIATES, EXTENDS) incrementally, starting with the highest-value ones.
- [x] `CALLS` — File → File (file A calls a function defined in file B)
  - [x] AST-based call detection via `SymbolVisitor.visit_Call()` — resolves Name, Attribute chains
  - [x] Call records saved to `calls.json` (call_id, file_id, caller_qualified_name, callee_expression, callee_qualified_name, start_line)
  - [x] Callee-to-file resolution via symbol qualified_name → file_id mapping
  - [x] `project_calls()` in kuzu_projection.py creates CALLS edges in standard+full modes
  - [x] CALLS registered in graph_registry.py (moved from FUTURE to active, added to EDGE_LABEL_MAP)
  - [x] CALLS added to TypeScript RELATIONSHIP_TYPES in route.ts
- [ ] `INSTANTIATES` — Function → Class (function instantiates this class) — planned
- [ ] `EXTENDS` — Class → Class (class extends another class) — planned
- [ ] `READS_CONFIG` / `USES_ENTITY` refinements (granular per-symbol tracking) — planned

#### Sprint 4 — GraphViewer Update (COMPLETE)
**Goal:** Frontend reflects the stabilized, correct graph with all 16 edge types and traversal result support.
- [x] Render all 16 edge types (15 stored + LIKELY_IMPACTS) with distinct colors via `EDGE_COLORS` + `EDGE_STYLES` (dash/width per type)
- [x] Visually distinguish stored factual edges from computed traversal results (dotted + rose color for traversal edges)
- [x] Add edge type filters (checkboxes per edge type with Eye/EyeOff show-all/hide-all)
- [x] Add depth controls for traversal queries (Depth 1–4 selector)
- [x] Show explainable paths in UI (toggle per impact candidate, edge chain + confidence %)
- [x] Dynamic `buildStylesheet()` applies per-edge-type visibility in real-time
- [x] Update legend with 8 edge types displayed (was 3)
- [x] `GraphViewer.tsx` rewritten — `EDGE_COLORS`, `EDGE_STYLES`, `EDGE_LABELS` maps for all 16 types

### Phase 26 — Optimization, Testing & System Verification
*(See docs/26_optimization_plan.md for full plan)*

**Goal:** Harden the codebase after Phase 25's graph architecture refactor. Clean up diagnostic artifacts, add tests for new code, verify end-to-end system health.

#### Sprint 1 — Code Hygiene & Cleanup (COMPLETE)
- [x] 1.1 Remove diagnostic files from repo root (7 files)
- [x] 1.2 Remove diagnostic scripts from `src/` (3 files)
- [x] 1.3 Fix stale DB path in `scope_engine.py`
- [x] 1.4 Replace LIKELY_IMPACTS queries in scope engine with traversal
- [x] 1.5 Fix `progressive_init.py` LIKELY_IMPACTS reference (no refs found — already clean)
- [x] 1.6 Clean unused import in `kuzu_projection.py` (no unused import found)
- [x] 1.7 Update `.gitignore`

#### Sprint 2 — Testing (COMPLETE)
- [x] 2.1 `tests/test_graph_registry.py` — registry constant validation
- [x] 2.2 `tests/test_traversal.py` — BFS engine unit tests
- [x] 2.3 `tests/test_calls_extraction.py` — AST call extraction tests
- [x] 2.4 `tests/test_contract_consistency.py` — Python/TS cross-verification
- [x] 2.5 Run existing test suite (regression check)

#### Sprint 3 — Verification & Hardening (COMPLETE)
- [x] 3.1 Pipeline smoke test: 11/11 steps passed (384.7s), graph projection 24,960 files/70,729 symbols (408.1s)
- [x] 3.2 Build `ais-rts doctor` CLI — `src/cli/doctor.py` with 34 env/project/extraction/graph/frontend checks
- [x] 3.3 Migrate from LIKELY_IMPACTS to bounded traversal:
  - [x] MCP server (`ais_rts_server.py`) — impact_analysis tool + DB path fixed
  - [x] Progressive init (`progressive_init.py`) — `_get_file_details` + `_suggest_next_targets`
- [x] 3.4 Performance baseline: scope resolution avg 0.34s/query, graph healthy (164,982 nodes, 192,082 edges)
- [x] 3.5 `ais-rts doctor` output: 30/34 checks passed (graph healthy, MCP registered, frontend available)

### Future (Post-V1)
- [ ] Tree-sitter multi-language extraction (JS, TS, Go, Rust)
- [ ] Vector embedding search for semantic scope resolution
- [ ] INSTANTIATES / EXTENDS edge extraction
- [ ] READS_CONFIG / USES_ENTITY per-symbol refinement
- [ ] Reverse caller query in scope engine


├── README.md
├── CLAUDE.md
├── pyproject.toml
├── setup.cfg
├── setup.py
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example
├── .gitignore
├── LICENSE
├── .github/
│   └── workflows/
│       └── ci.yml
├── docs/
│   ├── 00_getting_started.md
│   ├── 00_terminology.md
│   ├── 01_repo_structure.md
│   ├── ...
│   ├── 16_quickstart.md
│   ├── 17_cli_guide.md
│   ├── 18_install_guide.md
│   ├── 19_dashboard_guide.md
│   ├── 20_semantic_search_guide.md
│   ├── 21_troubleshooting.md
│   ├── 22_api_reference.md
│   └── 23_deployment_guide.md
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   ├── tailwind.config.ts
│   ├── next.config.js
│   └── src/
│       ├── __tests__/
│       ├── app/
│       │   ├── api/
│       │   │   └── ais-rts/
│       │   │       └── graph/
│       │   │           └── route.ts
│       │   ├── graph/
│       │   │   └── page.tsx
│       │   ├── login/
│       │   ├── scope/
│       │   ├── users/
│       │   ├── globals.css
│       │   ├── layout.tsx
│       │   └── page.tsx
│       ├── components/
│       │   ├── AuthGuard.tsx
│       │   ├── GraphViewer.tsx
│       │   ├── Header.tsx
│       │   └── Sidebar.tsx
│       └── lib/
│           ├── auth.tsx
│           └── utils.ts
├── hooks/
│   └── pre-commit.py
├── scripts/
│   └── run_all_extractors.py
├── src/
│   ├── classifiers/
│   │   ├── file_classifier.py
│   │   └── semantic_classifier.py
│   ├── cli/
│   │   ├── main.py
│   │   ├── backup.py
│   │   ├── clean.py
│   │   ├── deploy.py
│   │   ├── health.py
│   │   ├── init_project.py
│   │   └── project_registry.py
│   ├── contracts/
│   ├── extractors/
│   │   ├── config_extractor.py
│   │   ├── data_entity_extractor.py
│   │   ├── endpoint_extractor.py
│   │   ├── file_discovery_extractor.py
│   │   ├── import_extractor.py
│   │   ├── incremental_extractor.py
│   │   ├── project_manifest_extractor.py
│   │   └── python_symbol_extractor.py
│   ├── graph/
│   │   ├── derived_relationship_generator.py
│   │   ├── graph_schema.py
│   │   └── kuzu_projection.py
│   ├── initialization/
│   │   └── progressive_init.py
│   ├── mcp/
│   │   └── ais_rts_server.py
│   ├── measurement/
│   │   └── session_tracker.py
│   ├── scope/
│   │   └── scope_engine.py
│   ├── validation/
│   │   ├── contract_validator.py
│   │   └── fix_data_issues.py
│   └── webhook/
│       └── server.py
├── tests/
│   ├── test_end_to_end.py
│   ├── test_extractors.py
│   ├── test_scope_engine.py
│   ├── fixtures/
│   │   └── expected/
│   └── utils/
│       └── test_helpers.py
└── data/
    ├── extracted/
    ├── semantic/
    ├── derived/
    ├── scope/
    ├── graph/
    ├── tracking/
    ├── validation/
    └── measurement/

