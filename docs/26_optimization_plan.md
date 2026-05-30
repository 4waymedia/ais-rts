# Phase 26 — Optimization, Testing & System Verification

**Status:** Sprint 1 In Progress  
**Created:** 2026-05-29  
**Goal:** Harden the codebase after Phase 25's graph architecture refactor. Clean up diagnostic artifacts, add tests for new code, verify end-to-end system health.

---

## Sprint 1 — Code Hygiene & Cleanup

| # | Task | Files | Status |
|---|------|-------|--------|
| 1.1 | Remove diagnostic files from repo root | `_diag_test_db`, `check_phase3.py`, `check_phase4.py`, `test_debug.py`, `test_kuzu_insert.py`, `test_print.py`, `output.txt` | [ ] |
| 1.2 | Remove diagnostic scripts from `src/` | `src/test_config_usage.py`, `src/test_data_entity_usage.py`, `src/test_endpoint_usage.py` | [ ] |
| 1.3 | Fix stale DB path in `scope_engine.py` | `src/scope/scope_engine.py` (line 480: `data/graph/ais_rts.kuzudb` → `.ais-rts/data/graph/graph.kuzudb`) | [ ] |
| 1.4 | Replace LIKELY_IMPACTS queries in scope engine | `src/scope/scope_engine.py` (`get_file_details()` lines 277-282) — use `traversal_to_impact_candidates()` | [ ] |
| 1.5 | Fix `progressive_init.py` LIKELY_IMPACTS reference | `src/initialization/progressive_init.py` — Phase 14 expansion uses old edges | [ ] |
| 1.6 | Clean unused import in `kuzu_projection.py` | `src/graph/kuzu_projection.py` — `RELATIONSHIP_TABLE_SET` imported but unused directly | [ ] |
| 1.7 | Update `.gitignore` | Add `_diag_test_db`, `check_phase*.py`, `test_debug.py`, `test_print.py`, `output.txt`, `src/test_*.py` diagnostic patterns | [ ] |

---

## Sprint 2 — Testing

| # | Test File | What It Covers | Status |
|---|-----------|----------------|--------|
| 2.1 | `tests/test_graph_registry.py` | `NODE_TYPES` (15) and `RELATIONSHIP_TYPES` (15) count, `export_json()` output, `DEFAULT_DB_PATH` correctness, `FUTURE_USAGE_EDGES`, `EDGE_LABEL_MAP` entry for CALLS | [ ] |
| 2.2 | `tests/test_traversal.py` | BFS traversal: cycle detection, depth limits, node limit enforcement, edge allowlists, stop conditions, path output, impact candidate ranking, `TraversalStats` | [ ] |
| 2.3 | `tests/test_calls_extraction.py` | `SymbolVisitor.visit_Call()` on simple `Name()` and `Attribute().chain()` calls, `_resolve_call_target()` tuple returns, `PythonSymbolExtractor.extract_calls()` on fixture Python source | [ ] |
| 2.4 | `tests/test_contract_consistency.py` | Python `graph_registry.py` NODE_TYPES/RELATIONSHIP_TYPES match TypeScript `route.ts` constants, DB path matching | [ ] |
| 2.5 | **Run existing test suite** | `test_end_to_end.py`, `test_extractors.py`, `test_scope_engine.py` — verify no regressions from Phase 25 | [ ] |

---

## Sprint 3 — Verification & Hardening

| # | Task | Files | Status |
|---|------|-------|--------|
| 3.1 | Pipeline smoke test | `ais-rts analyze` → `ais-rts project` → `/api/ais-rts/graph/health` → traversal query → graph API returns all 15 edge types | [ ] |
| 3.2 | Build `ais-rts doctor` CLI | `src/cli/doctor.py` — validate Python version, Kùzu installed, DB exists, table counts, missing expected tables, unexpected tables | [ ] |
| 3.3 | Migrate scope engine from LIKELY_IMPACTS to traversal | `src/scope/scope_engine.py` — replace old `get_file_details()` edge queries with `BoundedGraphTraversal` calls | [ ] |
| 3.4 | Performance baseline | Run `scripts/benchmark_load.py` post-refactor; record extraction, projection, traversal times | [ ] |
| 3.5 | Update documentation | Add Phase 26 section to `PROGRESS.md`; finalize this plan | [ ] |

---

## Files Changed Summary

| File | Sprint | Action |
|------|--------|--------|
| `_diag_test_db` | S1 | DELETED |
| `check_phase3.py` | S1 | DELETED |
| `check_phase4.py` | S1 | DELETED |
| `test_debug.py` | S1 | DELETED |
| `test_kuzu_insert.py` | S1 | DELETED |
| `test_print.py` | S1 | DELETED |
| `output.txt` | S1 | DELETED |
| `src/test_config_usage.py` | S1 | DELETED |
| `src/test_data_entity_usage.py` | S1 | DELETED |
| `src/test_endpoint_usage.py` | S1 | DELETED |
| `src/graph/kuzu_projection.py` | S1 | MODIFIED |
| `src/scope/scope_engine.py` | S1, S3 | MODIFIED |
| `src/initialization/progressive_init.py` | S1 | MODIFIED |
| `.gitignore` | S1 | MODIFIED |
| `src/cli/doctor.py` | S3 | **NEW** |
| `tests/test_graph_registry.py` | S2 | **NEW** |
| `tests/test_traversal.py` | S2 | **NEW** |
| `tests/test_calls_extraction.py` | S2 | **NEW** |
| `tests/test_contract_consistency.py` | S2 | **NEW** |
| `docs/26_optimization_plan.md` | — | **NEW** |
| `PROGRESS.md` | — | MODIFIED |

---

## Progress

### Completion Notes

| Date | Sprint | Notes |
|------|--------|-------|
| 2026-05-29 | — | Phase 26 planned. Identified 10 diagnostic files, 3 stale references, 0 new tests for Phase 25 code, and 3 verification tasks. |
| | | |