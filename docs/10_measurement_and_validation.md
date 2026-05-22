# Measurement and Validation

## Purpose

This document defines how AIS-RTS should be evaluated.

AIS-RTS should not only feel useful. It should measurably improve AI-assisted development by reducing hallucination, unnecessary file loading, context waste, and correction cycles.

## Core Evaluation Question

Does AIS-RTS help an AI agent make the correct change faster, with fewer wrong assumptions, and less unnecessary context?

## Primary Metrics

Track these per AI coding session:

- total conversation tokens used
- number of files opened
- number of unnecessary files opened
- time to first correct edit
- number of correction turns
- number of hallucinated function names
- number of hallucinated file paths
- number of hallucinated parameters
- number of search/grep operations
- number of AIS-RTS scope lookups
- whether a context limit warning occurred
- whether the task completed in one session
- whether the final change passed validation

## Anti-Hallucination Metrics

AIS-RTS should specifically reduce:

- invented symbols
- invented parameters
- wrong files
- missing dependencies
- missed config keys
- missed data entities
- edits to deprecated code
- broad unnecessary refactors

## Before/After Comparison

Compare development sessions with and without AIS-RTS.

### Baseline

AI agent works from normal repo access, search, and user instructions.

### AIS-RTS Mode

AI agent starts by requesting a scope packet, then inspects only relevant source files before editing.

Compare:

```txt
No index
vs.
Compact index
vs.
AIS-RTS canonical metadata
vs.
AIS-RTS + graph relationships
```

## Suggested Benchmark Tasks

Use repeatable project tasks:

1. Add a route.
2. Modify an existing API response.
3. Find where DB config is loaded.
4. Add a field to a schema/model.
5. Fix a broken import.
6. Trace an auth flow.
7. Update a frontend component using an API endpoint.
8. Find all callers of a function.
9. Refactor a utility safely.
10. Explain the architecture of one feature.
11. Fix expired JWT logout.
12. Add a background worker.
13. Add PDF ingestion.
14. Update dashboard filters.
15. Fix Mermaid rendering.

## Session Result Contract

Suggested JSON record:

```json
{
  "session_id": "sess_001",
  "task_name": "Fix expired JWT logout",
  "mode": "ais_rts_scope_first",
  "tokens_used": 18322,
  "files_opened": 6,
  "unnecessary_files_opened": 1,
  "hallucinated_symbols": 0,
  "hallucinated_files": 0,
  "correction_turns": 1,
  "scope_lookups": 1,
  "context_warning": false,
  "completed_in_one_session": true,
  "validation_passed": true,
  "notes": [
    "Scope packet correctly identified auth cookie helper and logout route."
  ]
}
```

## Weekly Evaluation

Track over a week:

- work sessions completed inside a fixed time window
- context warnings encountered
- average files inspected per task
- average correction turns
- average time to scoped plan
- average time to completed edit
- number of failed edits due to wrong assumptions

## Scope Quality Metrics

A scope packet should be evaluated on:

- precision: how many returned files actually mattered
- recall: whether critical files were missing
- ranking quality: whether the most important files appeared first
- explanation quality: whether reasons were useful
- validation usefulness: whether suggested checks caught real issues
- exclusion quality: whether deprecated/unrelated files were correctly excluded

## Target Outcomes

AIS-RTS should aim to:

- reduce unnecessary file inspection
- reduce hallucinated symbols and paths
- improve first-edit accuracy
- reduce correction turns
- delay or avoid context limit warnings
- increase completed tasks per session window
- improve developer confidence before edits

## Final Summary

The strongest measurement is not raw token savings alone.

The strongest measurement is whether AIS-RTS helps AI identify the correct scope and make safe, accurate code changes with fewer wrong assumptions.
