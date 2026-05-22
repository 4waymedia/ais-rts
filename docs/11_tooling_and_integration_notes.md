# Tooling and Integration Notes

## Purpose

AIS-RTS is not only a file format or graph schema. Its value depends on workflow integration.

The system becomes powerful when AI agents automatically know to use it, metadata stays fresh, and scope packets are available before edits happen.

## Lessons from LSDF Usage Feedback

Recent LSDF usage feedback showed several important patterns worth preserving in AIS-RTS.

### Auto-Loading Matters

If agent instructions are available from session start, the user does not need to remind the AI to use the index.

AIS-RTS should support an agent boot file such as:

```txt
CLAUDE.md
```

or future equivalents like:

```txt
.agent/BOOT.md
.agent/rules.md
.ais-rts/source_map.json
```

The boot instructions should tell agents:

1. Do not scan randomly.
2. Query scope first.
3. Use validated metadata before assumptions.
4. Escalate to source only when needed.
5. Preserve layer separation.

### Hooks Matter

Manual metadata maintenance will fail.

AIS-RTS should support hooks that regenerate metadata automatically.

Recommended command:

```bash
ais-rts install-hooks
```

Pre-commit behavior should:

- detect changed files
- regenerate affected metadata
- validate contracts
- refresh derived relationships
- optionally rebuild graph projection
- fold generated metadata into the same commit
- avoid blocking commits unless validation is configured as strict

### Freshness Matters

Stale detection should be first-class.

AIS-RTS should track:

- file hash
- content hash
- symbol hash
- imports hash
- semantic hash, if applicable
- scan timestamp
- scan version

Suggested freshness statuses:

```txt
fresh
source_changed
signature_changed
body_changed
relationship_changed
missing_index
stale_index
validation_failed
```

### Encoding Safety Matters

Windows and CI environments can fail when tools print unsupported Unicode characters.

AIS-RTS should force UTF-8 output where possible and support ASCII-safe modes.

Recommended CLI options:

```bash
ais-rts scan --ascii
ais-rts scan --no-emoji
ais-rts validate --ci
```

Python output should use safe encoding behavior:

```python
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
```

File IO should explicitly use UTF-8:

```python
Path(path).read_text(encoding="utf-8", errors="replace")
Path(path).write_text(content, encoding="utf-8")
```

### Tiered Metadata Matters

Agents should not need the full detail layer for every task.

AIS-RTS should support escalation tiers.

Example:

```txt
source_map.min.json       # compact file/symbol summary
source_map.detail.json    # signatures, imports, relationships
source_map.semantic.json  # responsibilities, features, summaries
source_map.full.json      # fuller docstrings, excerpts, validation notes
```

Agents should load the smallest useful layer first.

## Suggested CLI

```bash
ais-rts init
ais-rts scan
ais-rts scan --file backend/core/outline_manager.py
ais-rts scan --folder backend/core --depth 1
ais-rts scan --request "change the login flow"
ais-rts validate
ais-rts graph rebuild
ais-rts scope "change the login flow"
ais-rts suggest-expansion
ais-rts install-hooks
```

## Suggested MCP Tools

AIS-RTS should eventually expose MCP tools such as:

- `resolve_scope`
- `scan_project`
- `scan_folder`
- `scan_file`
- `scan_request`
- `validate_contracts`
- `suggest_expansion`
- `get_file_context`
- `get_symbol_context`
- `get_feature_context`

## Pre-Commit Hook Strategy

Recommended hook stages:

1. Identify changed source files.
2. Re-run extraction only for affected files where possible.
3. Recompute affected imports, symbols, configs, and entities.
4. Re-run validation.
5. Update derived relationships for impacted nodes.
6. Write refreshed canonical JSON.
7. Stage generated metadata if configured.
8. Print concise status.

## CI Strategy

CI should run stricter checks than local development.

Recommended CI checks:

- canonical contract validation
- cross-reference validation
- stale metadata detection
- UTF-8 output test
- graph projection load test
- scope query smoke test

## Final Summary

The surrounding workflow is part of the AIS-RTS product. Auto-loading, hooks, freshness checks, tiered metadata, and encoding safety turn a source map into reliable infrastructure for AI-assisted coding.
