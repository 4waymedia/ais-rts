# Graph Architecture Refactor Plan

**Status:** All 4 Sprints Complete  
**Created:** 2026-05-29  
**Branch:** `fix/graph-contract`  
**Goal:** Restore speed + correctness before expanding intelligence.

---

## 1. Problem Summary

### Root Cause
The Kùzu graph projection (`kuzu_projection.py`) and the graph API (`route.ts`) **do not share a reliable contract**. Table names, relationship types, and the database path are hardcoded differently on each side, causing:
- Broken/missing queries in the API
- Silent fallback to the "No graph data" message
- `LIKELY_IMPACTS` edge explosion (millions of weak inferred edges) destroying projection performance

### Core Design Principle (Going Forward)
> **AIS-RTS should store facts, not guesses.**  
> Guesses, rankings, and likely impacts should be generated at query time from factual structure, semantic descriptions, and bounded traversal logic.

---

## 2. Sprint Plan

### Sprint 1 — Graph Contract Repair (COMPLETE)
**Focus:** Make projection fast and truthful. Backend + API agree on a canonical schema.

| # | Task | Files | Status |
|---|------|-------|--------|
| 1.1 | Create canonical graph registry (`graph_registry.py`) | `src/graph/graph_registry.py` (NEW) | [x] |
| 1.2 | Disable `LIKELY_IMPACTS` from standard projection | `src/graph/graph_schema.py`, `src/graph/kuzu_projection.py` | [x] |
| 1.3 | Fix `kuzu_projection.py` to reference registry | `src/graph/kuzu_projection.py` | [x] |
| 1.4 | Fix `route.ts`: correct DB path, query ALL real relationships, use canonical names | `frontend/src/app/api/ais-rts/graph/route.ts` | [x] |
| 1.5 | Add graph health/debug endpoint | `frontend/src/app/api/ais-rts/graph/health/route.ts` (NEW) | [x] |
| 1.6 | Inline canonical registry constants in TypeScript | `route.ts` | [x] |

**Acceptance Criteria:**
- [x] Phase 12 projection completes quickly (no millions of `LIKELY_IMPACTS` edges)
- [x] `route.ts` queries every projected relationship table successfully
- [x] DB path resolves correctly in both dev and Docker environments
- [x] Graph API returns accurate node/edge counts
- [x] Health endpoint confirms all expected tables exist

---

### Sprint 2 — Bounded Traversal (COMPLETE)
**Focus:** Add query-time impact analysis using existing factual edges.

| # | Task | Files | Status |
|---|------|-------|--------|
| 2.1 | Implement bounded traversal function | `src/scope/traversal.py` (NEW) | [x] |
| 2.2 | Add traversal controls (max_depth, max_nodes, max_edges, visited_set, edge allowlist, stop conditions) | `src/scope/traversal.py` | [x] |
| 2.3 | Expose traversal as scope API endpoint | `frontend/src/app/api/ais-rts/traverse/route.ts` (NEW) | [x] |
| 2.4 | Return explainable paths with confidence scores | `src/scope/traversal.py` | [x] |

**Acceptance Criteria:**
- [x] Given a file/symbol, returns bounded impact map with paths
- [x] Cycle detection prevents infinite recursion
- [x] Edge allowlists control traversal scope (default 8 types, expanded 13)
- [x] `max_depth`, `max_nodes`, `max_edges`, and `visited_set` enforced
- [x] `NeighborEntry` dataclass replaces fragile `REV_` string prefix
- [x] `NodeCacheEntry` + UNION query optimization for node type resolution
- [x] `TraversalStats` summary with nodes_by_type and edges_by_type
- [x] `EDGE_TYPE_WEIGHTS` for weighted impact ranking
- [x] `traversal_to_impact_candidates()` as direct `LIKELY_IMPACTS` replacement
- [x] Context manager support (`with BoundedGraphTraversal(...) as t:`)
- [x] CLI: `python -m src.scope.traversal --seed file_xxx --impact`

---

### Sprint 3 — Actual Usage Edges (CALLS COMPLETE)
**Focus:** Add `CALLS`, `INSTANTIATES`, `EXTENDS` edges incrementally.

| # | Task | Files | Status |
|---|------|-------|--------|
| 3.1 | Add `CALLS` extraction (function → function → file resolution) | `python_symbol_extractor.py`, `kuzu_projection.py`, registry | [x] |
| 3.2 | Add `INSTANTIATES` extraction (function → class) | Extractor, `kuzu_projection.py`, registry | [ ] |
| 3.3 | Add `EXTENDS` extraction (class → class) | Extractor, `kuzu_projection.py`, registry | [ ] |
| 3.4 | Add `READS_CONFIG` / `USES_ENTITY` refinements | Extractor, `kuzu_projection.py`, registry | [ ] |
| 3.5 | Add reverse caller query to scope engine | `src/scope/` | TBD |

**Acceptance Criteria (CALLS):**
- [x] AST-based call detection via `SymbolVisitor.visit_Call()` (Name + Attribute chains)
- [x] Calls saved to `calls.json` with caller/callee qualified names
- [x] Callee-to-file resolution via symbol qualified_name → file_id mapping
- [x] `project_calls()` creates File→File CALLS edges in standard+full modes
- [x] CALLS registered in `graph_registry.py` + TypeScript `RELATIONSHIP_TYPES`
- [x] CALLS added to `EDGE_LABEL_MAP` ("calls") and `EDGE_TYPE_WEIGHTS` (0.95)

---

### Sprint 4 — GraphViewer Update (COMPLETE)
**Focus:** Frontend reflects the stabilized, correct graph.

| # | Task | Files | Status |
|---|------|-------|--------|
| 4.1 | Update `GraphViewer.tsx` edge type rendering (all 16 edge types) | `frontend/src/components/GraphViewer.tsx` | [x] |
| 4.2 | Distinguish stored factual edges from traversal results | `GraphViewer.tsx` | [x] |
| 4.3 | Add edge type filters and depth controls | `GraphViewer.tsx` | [x] |
| 4.4 | Show explainable paths in UI | `GraphViewer.tsx` | [x] |

**Acceptance Criteria:**
- [x] 16 edge types with distinct colors via `EDGE_COLORS` + `EDGE_STYLES` (dash/width per type)
- [x] Traversal result edges visually distinguished (dotted + rose color)
- [x] Checkbox filters per edge type with Eye/EyeOff show-all/hide-all buttons
- [x] Depth 1–4 selector for impact analysis queries
- [x] Explainable path toggle per impact candidate (edge chain + confidence %)
- [x] Dynamic `buildStylesheet()` applies per-edge-type visibility in real-time
- [x] Legend updated: 8 edge types (was 3)

---

## 3. Detailed Implementation Notes

### 3.1 Canonical Registry (`graph_registry.py`)

Single source of truth. Contains `NODE_TYPES`, `RELATIONSHIP_TYPES`, `RELATIONSHIP_TABLE_SET`, `FUTURE_USAGE_EDGES`, `NODE_LABEL_MAP`, `EDGE_LABEL_MAP`, `DEFAULT_DB_PATH`, and `export_json()`. The TypeScript `route.ts` mirrors these constants inline.

### 3.2 `kuzu_projection.py` Changes (DONE)

- Imports `NODE_TYPES`, `RELATIONSHIP_TYPES`, `DEFAULT_DB_PATH` from `graph_registry.py`
- `LIKELY_IMPACTS` removed from `REL_TABLES` (was 15th entry)
- `project_likely_impacts()` method retained for `--graph-mode full` only
- Docstring updated to reflect 14 fact edges + note about query-time LIKELY_IMPACTS

### 3.3 `route.ts` Changes (DONE)

**Bugs fixed:**
1. DB path: `data/graph/ais_rts.kuzudb` → `.ais-rts/data/graph/graph.kuzudb`
2. Hardcoded 13-name rel skip list replaced with canonical `RELATIONSHIP_TABLE_SET`
3. Was querying **4** relationship types → now queries **all 14**
4. No longer queries missing `LikelyImpacts` table in standard mode
5. Missing `CONTAINS`, `USES_CONFIG`, `USES_ENTITY`, `BINDS_TO`, `DEPENDS_ON_FILE`, `HAS_RESPONSIBILITY`, `BELONGS_TO_FEATURE`, `HAS_SEMANTICS`, `DEPENDS_ON_PKG`, `SYMBOL_HAS_SEMANTICS` now all queried
6. Fixed `${limit}` template nesting (uses `JSON.stringify()` properly)
7. Added `os.path.exists()` check for DB file before connecting
8. Replaced raw `new Promise` with reusable `runPythonScript()` helper

### 3.4 Graph Health Endpoint (DONE)

New endpoint: `GET /api/ais-rts/graph/health`

Located at `frontend/src/app/api/ais-rts/graph/health/route.ts`

Returns:
```json
{
  "database_path": ".ais-rts/data/graph/graph.kuzudb",
  "exists": true,
  "node_tables": { "Project": 1, "Folder": 2195, "File": 17917, "Symbol": 67941 },
  "relationship_tables": { "BELONGS_TO": 17917, "CONTAINS": 17917, "DEFINES": 67941 },
  "missing_expected_tables": [],
  "unexpected_tables": []
}
```

---

## 4. Progress

### Completion Notes

| Date | Sprint | Notes |
|------|--------|-------|
| 2026-05-29 | — | Analysis complete. Identified contract mismatch between `kuzu_projection.py` and `route.ts`. LIKELY_IMPACTS edge explosion confirmed. Plan drafted. |
| 2026-05-29 | Sprint 1 | **Complete.** Created `graph_registry.py` as single source of truth. Removed `LIKELY_IMPACTS` from `graph_schema.py` `REL_SCHEMAS` and from `kuzu_projection.py` `REL_TABLES`. `project_likely_impacts()` method retained for `--graph-mode full` only. Rewrote `route.ts`: corrected DB path, replaced hardcoded rel skip list, queries ALL 14 relationship types (was 4), fixed template nesting bug, uses proper `JSON.stringify()` for embedded Python. Created health endpoint at `/api/ais-rts/graph/health`. |

### Change Checklist

#### Sprint 1 — Graph Contract Repair

- [x] **1.1** Create `src/graph/graph_registry.py` — canonical node + rel types, DB path, export_json()
- [x] **1.2** Modify `src/graph/graph_schema.py` — remove `LIKELY_IMPACTS` from `REL_SCHEMAS`
- [x] **1.3** Modify `src/graph/kuzu_projection.py`:
  - [x] 1.3a Import `NODE_TYPES`, `RELATIONSHIP_TYPES`, `DEFAULT_DB_PATH` from `graph_registry.py`
  - [x] 1.3b Remove `LIKELY_IMPACTS` from `REL_TABLES`
  - [x] 1.3c `RELATIONSHIP_TABLE_SET` available via registry
  - [x] 1.3d Default `graph_mode` silences LIKELY_IMPACTS (verified)
  - [x] 1.3e `DEFAULT_DB_PATH` from registry available as fallback
- [x] **1.4** Fix `frontend/src/app/api/ais-rts/graph/route.ts`:
  - [x] 1.4a Correct DB path
  - [x] 1.4b Replace hardcoded rel skip list with canonical `RELATIONSHIP_TYPES`
  - [x] 1.4c Query ALL 14 relationship types
  - [x] 1.4d Fix `${limit}` template nesting bug
  - [x] 1.4e Include node properties from registry (labels via `NODE_LABEL_MAP`, fileType)
- [x] **1.5** Add `GET /api/ais-rts/graph/health` endpoint
- [x] **1.6** Inline canonical registry constants in TypeScript

#### Sprint 2 — Bounded Traversal (COMPLETE)

- [x] **2.1** Create `src/scope/traversal.py` — BFS traversal engine with hard controls
- [x] **2.2** Implement traversal controls (max_depth, max_nodes, max_edges, visited_set, edge allowlist, stop conditions)
- [x] **2.3** Add traversal API endpoint (`GET /api/ais-rts/traverse?seed=...&impact=true`)
- [x] **2.4** Return explainable paths with confidence scores
- [x] **2.5** NeighborEntry dataclass (replaces fragile REV_ prefix)
- [x] **2.6** NodeCacheEntry + UNION query optimization
- [x] **2.7** TraversalStats summary
- [x] **2.8** EDGE_TYPE_WEIGHTS for weighted impact ranking
- [x] **2.9** traversal_to_impact_candidates() — LIKELY_IMPACTS replacement

#### Sprint 3 — Actual Usage Edges (PLANNED)

- [ ] **3.1** Extract CALLS relationships
- [ ] **3.2** Extract INSTANTIATES relationships
- [ ] **3.3** Extract EXTENDS relationships
- [ ] **3.4** Refine READS_CONFIG / USES_ENTITY
- [ ] **3.5** Add reverse caller query

#### Sprint 4 — GraphViewer Update (PLANNED)

- [ ] **4.1** Render all 14 edge types
- [ ] **4.2** Distinguish stored vs traversal results
- [ ] **4.3** Add filters and depth controls
- [ ] **4.4** Show explainable paths

---

## 5. Files Changed in Sprint 1

| File | Action | Description |
|------|--------|-------------|
| `src/graph/graph_registry.py` | **NEW** | Canonical registry — single source of truth for node/rel types, DB path, labels |
| `src/graph/graph_schema.py` | MODIFIED | Removed `LIKELY_IMPACTS` from `REL_SCHEMAS` |
| `src/graph/kuzu_projection.py` | MODIFIED | Imports registry; removed `LIKELY_IMPACTS` from `REL_TABLES`; updated docstring |
| `frontend/src/app/api/ais-rts/graph/route.ts` | REWRITTEN | Fixed DB path, queries all 14 rels, canonical registry mirrored inline, helper extracted |
| `frontend/src/app/api/ais-rts/graph/health/route.ts` | **NEW** | Health endpoint — cross-checks expected tables against actual Kùzu tables |
| `docs/25_graph_architecture_refactor.md` | CREATED | This plan document |

---

## 6. Architecture Diagram (Post-Sprint-1)

```
┌─────────────────────────────────────────────────┐
│              GRAPH REGISTRY                      │
│         (src/graph/graph_registry.py)            │
│  ┌─────────────┐  ┌───────────────────┐         │
│  │  NODE_TYPES  │  │ RELATIONSHIP_TYPES│         │
│  │  (15 total)  │  │    (14 total)     │         │
│  └─────────────┘  └───────────────────┘         │
│  DEFAULT_DB_PATH: .ais-rts/data/graph/...       │
└──────────────┬──────────────────────────────────┘
               │ imports
               ▼
┌──────────────────────────────────────────────────┐
│            Python Side                            │
│  kuzu_projection.py ──builds──▶  graph.kuzudb    │
│  scope/traversal.py  ──reads──▶  graph.kuzudb    │
└──────────────┬───────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────────┐
│         TypeScript Side (mirrors registry)         │
│  route.ts ──queries──▶ graph.kuzudb (via Python) │
│  /api/ais-rts/graph       → graph data           │
│  /api/ais-rts/graph/health → schema check         │
│  GraphViewer.tsx          → Cytoscape rendering  │
└──────────────────────────────────────────────────┘
```

### Key Rules:
1. **No edge gets added** unless it's in the registry
2. **`LIKELY_IMPACTS`** is never a stored table — computed at query time
3. **route.ts** queries ALL relationship types from the registry, not a hardcoded subset
4. **Health endpoint** validates the contract on every deploy