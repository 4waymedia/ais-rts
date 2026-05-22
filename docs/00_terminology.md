# Terminology

## AIS-RTS

AI Scope Relationship Tracking System.

A codebase intelligence layer that maps project structure, relationships, and change scope for AI-assisted development.

## Scope Packet

A compact AI-ready response that identifies the files, symbols, configs, data entities, dependencies, entrypoints, and likely impacts involved in a user request.

## Intent-to-Scope

The process of converting vague human development intent into an exact code-impact map.

Example:

```txt
"Change the login flow"
→ authentication feature
→ auth routes
→ token helpers
→ login UI
→ route guards
→ cookie config
→ session data
```

## Extracted Fact

A value directly extracted from source code or project structure.

Examples:

- file path
- symbol name
- function signature
- import statement
- decorator
- config key usage
- line range

## Semantic Inference

A meaning label assigned by rules or AI.

Examples:

- file responsibility
- feature ownership
- workflow role
- importance score
- core file status

## Derived Relationship

A relationship computed from facts or inferences.

Examples:

- `DEPENDS_ON`
- `LIKELY_IMPACTS`
- resolved import relationships
- ranked scope candidates

## Canonical Metadata

Stable JSON records used as the durable source of truth for AIS-RTS.

Kùzu and other projections should be rebuildable from canonical metadata.

## Graph Projection

A graph database representation of canonical metadata, used for traversal-heavy queries.

Kùzu is the planned V1 graph projection layer.

## Progressive Initialization

Incremental repository onboarding that starts from a file, folder, full project, or natural-language request and expands as needed.

## Filesystem Depth

How far downward AIS-RTS scans through folders.

## Relationship Depth

How far AIS-RTS expands through imports, calls, configs, data entities, feature relationships, and likely impacts.

## Guided Expansion

AIS-RTS recommendation of the next most useful files, folders, or symbols to scan.

## Freshness

The degree to which canonical metadata matches current source code.

Freshness can be tracked using file hashes, symbol hashes, import hashes, and scan timestamps.

## Verified

A fact confirmed by source extraction or source inspection.

## Inferred

A label or relationship produced by semantic classification or rules.

## Derived

A relationship computed from verified or inferred records.

## Unknown

A missing or uncertain part of the scope that requires user clarification or additional source inspection.

## Exclusion

A file, symbol, or area that AIS-RTS recommends not touching, usually because it is deprecated, unrelated, generated, or low confidence.
