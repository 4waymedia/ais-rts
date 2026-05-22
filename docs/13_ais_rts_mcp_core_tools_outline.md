# AIS-RTS MCP Core Tools Outline

## Purpose

This document defines the first core toolset for the AIS-RTS MCP server.

AIS-RTS should not depend only on instruction files such as `CLAUDE.md`, `.lsdf` files, or prompt reminders. Those files are valuable, but they are passive context. The MCP server turns AIS-RTS into an active project-intelligence layer that an AI coding agent must call before planning, editing, validating, or finalizing work.

The goal of this first MCP toolset is to make project understanding procedural instead of optional.

Instead of relying on the agent to remember instructions, AIS-RTS should expose tools that:

- Load project context intentionally.
- Resolve the scope of a user request.
- Identify required files before editing.
- Validate the agent's plan.
- Restrict edits to approved scope.
- Lookup files, symbols, routes, configs, schemas, and dependencies.
- Explain compact file-level meaning.
- Analyze downstream impact.
- Confirm protocol compliance.

---

# Tool Execution Model

The first AIS-RTS MCP server should encourage, and eventually enforce, this agent workflow:

```text
User request
  ↓
ais_rts.boot_context
  ↓
ais_rts.resolve_scope
  ↓
ais_rts.require_files
  ↓
Agent reads required files
  ↓
Agent proposes plan
  ↓
ais_rts.validate_plan
  ↓
Agent prepares edits
  ↓
ais_rts.validate_edit_scope
  ↓
Agent edits approved files only
  ↓
ais_rts.impact_analysis
  ↓
ais_rts.protocol_status
  ↓
Final response
```

This workflow prevents an agent from blindly modifying a project without first consulting the structured project intelligence layer.

---

# Core MCP Tool Index

| Tool | Primary Responsibility | Workflow Stage |
|---|---|---|
| `ais_rts.boot_context` | Load project manifest, active instructions, source maps, coding standards, and current state | Session start |
| `ais_rts.resolve_scope` | Convert a user request into relevant files, symbols, routes, configs, dependencies, and change zones | Before planning |
| `ais_rts.require_files` | Return exact files the agent must read before editing | Before file reads/edits |
| `ais_rts.validate_plan` | Check whether the proposed plan matches the resolved scope | Before editing |
| `ais_rts.validate_edit_scope` | Check whether intended edits stay within the approved boundary | Before applying edits |
| `ais_rts.lookup_symbol` | Find classes, functions, routes, config keys, tables, schemas, or components | Anytime lookup is needed |
| `ais_rts.explain_file` | Return compact semantic summary of a file | During understanding |
| `ais_rts.impact_analysis` | Identify what may break from a planned or completed change | Before/after edits |
| `ais_rts.protocol_status` | Confirm required context and protocol steps are complete | Throughout/final check |

---

# 1. `ais_rts.boot_context`

## Purpose

Loads the active AIS-RTS project context for the current repository or workspace.

This is the first tool an AI coding agent should call at the beginning of a session. Its job is to establish the canonical project intelligence layer before the agent attempts to inspect, plan, or edit source files.

## Why This Tool Exists

Instruction files can be skipped, diluted, or ignored. `boot_context` gives the agent a direct, structured way to initialize the project rules and current project map.

It turns this fragile instruction:

```text
Please read the project instructions before editing.
```

Into this operational step:

```text
Call ais_rts.boot_context and use the returned context contract before doing anything else.
```

## Responsibilities

`ais_rts.boot_context` should load and return:

- Project identity.
- Project root path.
- AIS-RTS manifest version.
- Active source-map/index files.
- Active instruction files.
- Coding standards.
- Architecture rules.
- Known project layers.
- Known package/module boundaries.
- Available MCP tools.
- Current scan status.
- Current graph/index freshness.
- Required workflow rules for the agent.

## Inputs

Suggested input schema:

```json
{
  "project_root": "string | optional",
  "session_id": "string | optional",
  "agent_id": "string | optional",
  "mode": "read_only | planning | editing | audit",
  "include_sources": true,
  "include_protocol": true,
  "include_tool_index": true
}
```

## Outputs

Suggested output schema:

```json
{
  "project": {
    "name": "string",
    "root": "string",
    "repo_url": "string | null",
    "language_stack": ["string"],
    "frameworks": ["string"]
  },
  "context": {
    "manifest_path": "string",
    "source_map_paths": ["string"],
    "instruction_paths": ["string"],
    "coding_standard_paths": ["string"],
    "graph_status": "available | missing | stale",
    "index_status": "fresh | stale | missing"
  },
  "protocol": {
    "must_resolve_scope_before_editing": true,
    "must_read_required_files": true,
    "must_validate_plan": true,
    "must_validate_edit_scope": true,
    "must_run_impact_analysis": true
  },
  "available_tools": [
    "ais_rts.resolve_scope",
    "ais_rts.require_files",
    "ais_rts.validate_plan"
  ],
  "status": "ready | degraded | blocked",
  "warnings": ["string"]
}
```

## Agent Usage Pattern

The agent should call this immediately after receiving a coding request.

Example agent behavior:

```text
I will load the AIS-RTS project context first, then resolve the scope before planning changes.
```

Then the agent calls:

```text
ais_rts.boot_context
```

## Validation Rules

The server should flag the context as degraded or blocked if:

- No project manifest is found.
- Source-map files are missing.
- The index is stale.
- The project root is ambiguous.
- The agent is not inside a recognized workspace.
- Required instruction files are unavailable.

## Failure Modes

Possible failure responses:

- `PROJECT_NOT_FOUND`
- `MANIFEST_MISSING`
- `SOURCE_MAP_MISSING`
- `INDEX_STALE`
- `PROJECT_ROOT_AMBIGUOUS`
- `PROTOCOL_CONFIG_INVALID`

## Future Extensions

Later versions may support:

- Multi-repository workspaces.
- User/team policy profiles.
- Branch-aware context.
- Git diff-aware boot state.
- Active task memory.
- IDE extension integration.
- CI policy integration.

---

# 2. `ais_rts.resolve_scope`

## Purpose

Converts a natural-language user request into a structured scope map.

This tool is the heart of AIS-RTS. It helps the agent understand where a change likely belongs before the agent opens random files or makes guesses.

## Why This Tool Exists

Most AI coding failures begin with bad scope discovery. The model guesses which files matter, misses dependencies, edits the wrong layer, or changes too much.

`resolve_scope` gives the agent a compact, structured answer to:

```text
What parts of this project are actually involved in this request?
```

## Responsibilities

`ais_rts.resolve_scope` should identify:

- Relevant files.
- Relevant functions/classes/components.
- Related routes/endpoints.
- Related config files.
- Related database tables/schemas.
- Related tests.
- Dependency chains.
- Likely change zones.
- Risk areas.
- Files that should not be touched.
- Whether additional project scanning is needed.

## Inputs

Suggested input schema:

```json
{
  "user_request": "string",
  "project_root": "string | optional",
  "session_id": "string | optional",
  "mode": "planning | editing | audit",
  "known_files": ["string"],
  "known_symbols": ["string"],
  "max_results": 25,
  "include_tests": true,
  "include_dependencies": true,
  "include_risks": true
}
```

## Outputs

Suggested output schema:

```json
{
  "request_summary": "string",
  "intent_type": "feature | bugfix | refactor | docs | config | test | unknown",
  "confidence": 0.0,
  "scope": {
    "primary_files": [
      {
        "path": "string",
        "reason": "string",
        "confidence": 0.0,
        "change_likelihood": "high | medium | low"
      }
    ],
    "secondary_files": [
      {
        "path": "string",
        "reason": "string",
        "confidence": 0.0
      }
    ],
    "symbols": [
      {
        "name": "string",
        "kind": "function | class | component | route | config | table | schema",
        "file": "string",
        "reason": "string"
      }
    ],
    "routes": ["string"],
    "configs": ["string"],
    "database_entities": ["string"],
    "tests": ["string"]
  },
  "change_zones": [
    {
      "zone": "string",
      "allowed": true,
      "reason": "string"
    }
  ],
  "risks": [
    {
      "risk": "string",
      "severity": "low | medium | high",
      "mitigation": "string"
    }
  ],
  "blocked": false,
  "blockers": ["string"]
}
```

## Agent Usage Pattern

The agent should call this before forming a code plan.

Example:

```text
User: Add a dashboard filter for videos by published date.
Agent calls: ais_rts.resolve_scope
```

AIS-RTS may return:

- Dashboard component file.
- Shared toolbar component.
- API route for videos.
- Backend query helper.
- Existing date preset registry.
- Tests for filtering.

## Validation Rules

The tool should return low confidence or blocked status if:

- The request is too vague.
- The project index is stale.
- No relevant files are found.
- Multiple unrelated scopes match.
- The request appears to cross major architecture boundaries.

## Failure Modes

Possible failure responses:

- `REQUEST_TOO_AMBIGUOUS`
- `NO_SCOPE_MATCH_FOUND`
- `MULTIPLE_SCOPE_MATCHES`
- `INDEX_STALE`
- `UNSUPPORTED_REQUEST_TYPE`

## Future Extensions

Later versions may include:

- Vector-assisted semantic lookup.
- Kùzu graph traversal.
- Historical edit memory.
- Feature ownership maps.
- Change-size estimation.
- Required skill/tool recommendations.

---

# 3. `ais_rts.require_files`

## Purpose

Returns the exact files an agent must read before editing.

This tool prevents agents from editing based only on summaries, guesses, or stale context.

## Why This Tool Exists

Even if scope resolution finds the right files, the agent still needs to inspect the current file contents before changing code. `require_files` creates a mandatory reading checklist.

## Responsibilities

`ais_rts.require_files` should return:

- Required files to read.
- Optional files to inspect.
- Files that provide context but should not be edited.
- Files that require caution.
- Minimum read requirements before plan validation.
- Reasons each file is required.

## Inputs

Suggested input schema:

```json
{
  "resolved_scope_id": "string | optional",
  "user_request": "string | optional",
  "candidate_files": ["string"],
  "mode": "planning | editing | audit",
  "include_tests": true,
  "include_configs": true,
  "include_docs": false
}
```

## Outputs

Suggested output schema:

```json
{
  "required_files": [
    {
      "path": "string",
      "reason": "string",
      "read_depth": "full | relevant_sections | signatures_only",
      "editable": true,
      "priority": "critical | high | medium | low"
    }
  ],
  "optional_files": [
    {
      "path": "string",
      "reason": "string",
      "read_depth": "full | relevant_sections | signatures_only"
    }
  ],
  "do_not_edit_files": [
    {
      "path": "string",
      "reason": "string"
    }
  ],
  "minimum_read_complete_when": {
    "all_critical_files_read": true,
    "all_high_priority_files_read": true
  },
  "blocked": false,
  "blockers": ["string"]
}
```

## Agent Usage Pattern

After `resolve_scope`, the agent calls `require_files` and reads each required file before proposing or applying code changes.

## Validation Rules

This tool should mark files as critical when they contain:

- Primary symbols to modify.
- Shared interfaces.
- Route definitions.
- Database models.
- Config loaders.
- Type definitions.
- Existing tests.
- Security-sensitive logic.

## Failure Modes

Possible failure responses:

- `NO_RESOLVED_SCOPE`
- `REQUIRED_FILE_MISSING`
- `FILE_ACCESS_DENIED`
- `UNREADABLE_FILE_TYPE`
- `INDEX_STALE`

## Future Extensions

Later versions may support:

- Tracking whether the agent actually read required files.
- File hash verification.
- IDE plugin read receipts.
- Read-depth enforcement.
- Code owner requirements.

---

# 4. `ais_rts.validate_plan`

## Purpose

Checks whether the agent's proposed plan matches the resolved scope and project rules.

This tool acts as a pre-edit checkpoint.

## Why This Tool Exists

Agents often produce reasonable-sounding plans that drift outside the actual request. `validate_plan` helps catch overreach before code is changed.

## Responsibilities

`ais_rts.validate_plan` should check:

- Whether the plan addresses the user request.
- Whether the plan uses the resolved files/symbols.
- Whether the plan omits required files.
- Whether the plan edits files outside scope.
- Whether the plan violates architecture rules.
- Whether the plan needs tests.
- Whether the plan introduces unnecessary refactors.
- Whether the plan should be blocked, revised, or approved.

## Inputs

Suggested input schema:

```json
{
  "user_request": "string",
  "resolved_scope_id": "string | optional",
  "plan": {
    "summary": "string",
    "steps": ["string"],
    "files_to_read": ["string"],
    "files_to_edit": ["string"],
    "symbols_to_modify": ["string"],
    "tests_to_run_or_update": ["string"]
  },
  "strictness": "advisory | standard | strict"
}
```

## Outputs

Suggested output schema:

```json
{
  "status": "approved | needs_revision | blocked",
  "score": 0.0,
  "matches_request": true,
  "matches_scope": true,
  "required_files_covered": true,
  "out_of_scope_items": [
    {
      "item": "string",
      "reason": "string",
      "severity": "low | medium | high"
    }
  ],
  "missing_items": [
    {
      "item": "string",
      "reason": "string"
    }
  ],
  "architecture_warnings": ["string"],
  "test_recommendations": ["string"],
  "required_plan_changes": ["string"]
}
```

## Agent Usage Pattern

Before editing, the agent should summarize its plan and submit it to AIS-RTS.

If AIS-RTS returns `needs_revision`, the agent revises the plan.

If AIS-RTS returns `blocked`, the agent should not edit.

## Validation Rules

The tool should block plans that:

- Edit files outside approved scope.
- Skip critical required files.
- Ignore known architecture boundaries.
- Introduce broad refactors unrelated to the request.
- Modify security/auth/database behavior without explicit scope.
- Modify generated files directly when source files should be changed instead.

## Failure Modes

Possible failure responses:

- `PLAN_MISSING`
- `PLAN_TOO_VAGUE`
- `NO_SCOPE_REFERENCE`
- `OUT_OF_SCOPE_EDITS`
- `REQUIRED_FILES_NOT_READ`
- `ARCHITECTURE_RULE_VIOLATION`

## Future Extensions

Later versions may support:

- Automatic plan patch suggestions.
- Risk scoring by file ownership.
- Test coverage mapping.
- Pull request preflight validation.
- CI integration.

---

# 5. `ais_rts.validate_edit_scope`

## Purpose

Checks whether intended edits are inside the approved file, symbol, and architectural boundary.

This tool acts as the last checkpoint before code changes are applied.

## Why This Tool Exists

A plan can be valid, but actual edits may drift. `validate_edit_scope` compares intended changes against the approved scope.

## Responsibilities

`ais_rts.validate_edit_scope` should validate:

- Files to be edited.
- Symbols to be modified.
- New files to be created.
- Files to be deleted or renamed.
- Cross-layer dependencies introduced by the change.
- Whether generated files are being edited directly.
- Whether protected files are being touched.
- Whether tests or docs should be updated.

## Inputs

Suggested input schema:

```json
{
  "resolved_scope_id": "string | optional",
  "validated_plan_id": "string | optional",
  "intended_edits": [
    {
      "path": "string",
      "operation": "create | update | delete | rename",
      "symbols": ["string"],
      "reason": "string"
    }
  ],
  "strictness": "advisory | standard | strict"
}
```

## Outputs

Suggested output schema:

```json
{
  "status": "approved | needs_revision | blocked",
  "approved_edits": [
    {
      "path": "string",
      "operation": "create | update | delete | rename"
    }
  ],
  "blocked_edits": [
    {
      "path": "string",
      "operation": "create | update | delete | rename",
      "reason": "string",
      "severity": "medium | high | critical"
    }
  ],
  "warnings": ["string"],
  "required_followups": ["string"]
}
```

## Agent Usage Pattern

The agent should call this after deciding exactly what files it intends to modify, but before applying edits.

## Validation Rules

The tool should block edits when:

- The file is outside resolved scope.
- The file is protected.
- The edit conflicts with the validated plan.
- The operation is destructive without explicit authorization.
- The agent attempts to modify a dependency without reading it first.
- The agent attempts to create a duplicate abstraction instead of using an existing one.

## Failure Modes

Possible failure responses:

- `NO_VALIDATED_PLAN`
- `EDIT_SCOPE_MISSING`
- `PROTECTED_FILE_EDIT`
- `OUT_OF_SCOPE_FILE`
- `DESTRUCTIVE_OPERATION_BLOCKED`
- `SYMBOL_NOT_FOUND`

## Future Extensions

Later versions may support:

- Git diff validation.
- Patch-level AST inspection.
- Symbol-level write locks.
- Test requirement enforcement.
- Security-sensitive file approval flows.

---

# 6. `ais_rts.lookup_symbol`

## Purpose

Finds a class, function, route, config key, table, schema, component, or other project symbol without requiring the agent to rescan the repository.

## Why This Tool Exists

Agents waste context and make mistakes when they manually search large repositories. `lookup_symbol` gives precise symbol discovery from the AIS-RTS index.

## Responsibilities

`ais_rts.lookup_symbol` should support lookup for:

- Functions.
- Classes.
- Methods.
- React/Vue/Svelte components.
- API routes.
- CLI commands.
- Config keys.
- Environment variables.
- Database tables.
- ORM models.
- Schemas.
- Types/interfaces.
- Constants.
- Files/modules.

## Inputs

Suggested input schema:

```json
{
  "query": "string",
  "kind": "any | function | class | component | route | config | env | table | schema | type | file",
  "project_root": "string | optional",
  "limit": 20,
  "include_references": true,
  "include_callers": true,
  "include_callees": true
}
```

## Outputs

Suggested output schema:

```json
{
  "matches": [
    {
      "name": "string",
      "kind": "function | class | component | route | config | env | table | schema | type | file",
      "path": "string",
      "line_start": 0,
      "line_end": 0,
      "signature": "string | null",
      "summary": "string",
      "confidence": 0.0,
      "references": [
        {
          "path": "string",
          "line": 0,
          "relationship": "calls | imports | configures | renders | queries | depends_on"
        }
      ]
    }
  ],
  "ambiguous": false,
  "suggestions": ["string"]
}
```

## Agent Usage Pattern

Use this when the agent needs to find the exact location of a symbol.

Examples:

```text
Find ConfigLoader.
Find /api/auth/google route.
Find video_chapters table usage.
Find UltimateToolbar component.
```

## Validation Rules

The tool should indicate ambiguity when:

- Multiple symbols share the same name.
- A symbol exists in generated and source files.
- A symbol appears in test fixtures only.
- The index is stale.

## Failure Modes

Possible failure responses:

- `SYMBOL_NOT_FOUND`
- `SYMBOL_AMBIGUOUS`
- `INDEX_STALE`
- `UNSUPPORTED_SYMBOL_KIND`

## Future Extensions

Later versions may support:

- Fuzzy matching.
- Semantic symbol search.
- Call graph expansion.
- Route-to-handler mapping.
- Database lineage lookup.
- Cross-repo symbol discovery.

---

# 7. `ais_rts.explain_file`

## Purpose

Returns a compact semantic summary of a file.

This tool helps agents understand a file quickly without dumping full contents into context.

## Why This Tool Exists

Large files are expensive for agents to read fully. But shallow summaries can be dangerous if they omit exports, dependencies, or risks. `explain_file` gives a structured explanation designed for coding agents.

## Responsibilities

`ais_rts.explain_file` should return:

- File purpose.
- Main responsibilities.
- Exports.
- Imports.
- Key symbols.
- Routes or components defined.
- Database/config usage.
- Side effects.
- Known dependencies.
- Known dependents.
- Risk notes.
- Related files.
- Whether the full file should be read before editing.

## Inputs

Suggested input schema:

```json
{
  "path": "string",
  "project_root": "string | optional",
  "detail_level": "brief | standard | detailed",
  "include_symbols": true,
  "include_dependencies": true,
  "include_risks": true,
  "include_related_files": true
}
```

## Outputs

Suggested output schema:

```json
{
  "path": "string",
  "language": "string",
  "file_type": "source | test | config | docs | generated | unknown",
  "summary": "string",
  "responsibilities": ["string"],
  "exports": [
    {
      "name": "string",
      "kind": "function | class | component | constant | type",
      "signature": "string | null",
      "summary": "string"
    }
  ],
  "imports": [
    {
      "source": "string",
      "imported": ["string"]
    }
  ],
  "routes": ["string"],
  "config_usage": ["string"],
  "database_usage": ["string"],
  "side_effects": ["string"],
  "related_files": [
    {
      "path": "string",
      "relationship": "imports | imported_by | tests | configures | renders | queries"
    }
  ],
  "risks": [
    {
      "risk": "string",
      "severity": "low | medium | high"
    }
  ],
  "must_read_full_file_before_editing": true
}
```

## Agent Usage Pattern

Use this tool before opening a large or unfamiliar file.

Example:

```text
Before reading a 2,000-line FastAPI router, call explain_file to understand its purpose, exports, routes, and related tests.
```

## Validation Rules

The tool should warn when:

- The file is too large.
- The summary is stale.
- The file has changed since indexing.
- The file contains generated code.
- The file touches security, auth, database, billing, or deployment logic.

## Failure Modes

Possible failure responses:

- `FILE_NOT_FOUND`
- `FILE_NOT_INDEXED`
- `FILE_TOO_LARGE_FOR_SUMMARY`
- `SUMMARY_STALE`
- `UNSUPPORTED_FILE_TYPE`

## Future Extensions

Later versions may support:

- Hierarchical file summaries.
- Function-level summaries.
- Token-budget optimized summaries.
- Change-aware summaries from git diffs.
- IDE hover integration.

---

# 8. `ais_rts.impact_analysis`

## Purpose

Given a planned change or changed file list, returns what else may break or need updating.

This tool helps the agent reason beyond the directly edited files.

## Why This Tool Exists

AI agents often stop once the local edit seems correct. Real projects break because downstream dependencies, tests, configs, routes, or schemas were not considered.

`impact_analysis` gives the agent a structured way to ask:

```text
If I change this, what else is affected?
```

## Responsibilities

`ais_rts.impact_analysis` should identify:

- Direct dependents.
- Indirect dependents.
- Tests likely affected.
- API contracts affected.
- Database schema effects.
- Config/env effects.
- Frontend/backend contract effects.
- Documentation that may need updating.
- Deployment risks.
- Security/auth implications.
- Suggested validation commands.

## Inputs

Suggested input schema:

```json
{
  "changed_files": ["string"],
  "changed_symbols": ["string"],
  "planned_change_summary": "string",
  "diff_summary": "string | optional",
  "include_tests": true,
  "include_runtime_risks": true,
  "include_docs": true,
  "depth": "direct | standard | deep"
}
```

## Outputs

Suggested output schema:

```json
{
  "impact_level": "low | medium | high | critical",
  "affected_files": [
    {
      "path": "string",
      "relationship": "imports | calls | renders | queries | configures | tests | deploys",
      "risk": "low | medium | high",
      "reason": "string"
    }
  ],
  "affected_symbols": [
    {
      "name": "string",
      "kind": "function | class | component | route | config | table | schema",
      "path": "string",
      "reason": "string"
    }
  ],
  "affected_tests": [
    {
      "path": "string",
      "reason": "string",
      "recommended": true
    }
  ],
  "contract_risks": [
    {
      "contract": "string",
      "risk": "string",
      "severity": "low | medium | high"
    }
  ],
  "validation_commands": ["string"],
  "required_followups": ["string"],
  "warnings": ["string"]
}
```

## Agent Usage Pattern

The agent should call this:

- Before making a risky change.
- After preparing edits.
- Before the final response.
- Before claiming a task is complete.

## Validation Rules

The tool should escalate impact level when changes affect:

- Shared utilities.
- Auth/session logic.
- Database schemas.
- Public API contracts.
- Payment/billing logic.
- Deployment config.
- Core UI state management.
- Generated data contracts.

## Failure Modes

Possible failure responses:

- `NO_CHANGED_FILES`
- `FILE_NOT_INDEXED`
- `DEPENDENCY_GRAPH_MISSING`
- `IMPACT_DEPTH_UNSUPPORTED`
- `INDEX_STALE`

## Future Extensions

Later versions may support:

- Full graph-backed dependency traversal.
- Runtime trace integration.
- Test selection automation.
- Pull request risk comments.
- CI gate integration.
- Historical bug correlation.

---

# 9. `ais_rts.protocol_status`

## Purpose

Confirms whether the agent has loaded required context and completed required pre-edit workflow steps.

This tool is the compliance/status checkpoint for AIS-RTS.

## Why This Tool Exists

Agents can claim they followed instructions without actually completing the required process. `protocol_status` provides a structured status report of the session workflow.

## Responsibilities

`ais_rts.protocol_status` should report:

- Whether boot context was loaded.
- Whether scope was resolved.
- Whether required files were identified.
- Whether required files were read.
- Whether the plan was validated.
- Whether edit scope was validated.
- Whether impact analysis was run.
- Whether unresolved blockers remain.
- Whether the agent can edit.
- Whether the agent can finalize.

## Inputs

Suggested input schema:

```json
{
  "session_id": "string | optional",
  "agent_id": "string | optional",
  "user_request_id": "string | optional",
  "include_history": true,
  "include_blockers": true
}
```

## Outputs

Suggested output schema:

```json
{
  "session_id": "string",
  "protocol_state": "not_started | booted | scoped | planned | edit_approved | edited | impact_checked | complete | blocked",
  "checks": {
    "boot_context_loaded": true,
    "scope_resolved": true,
    "required_files_identified": true,
    "required_files_read": false,
    "plan_validated": false,
    "edit_scope_validated": false,
    "impact_analysis_completed": false
  },
  "can_plan": true,
  "can_edit": false,
  "can_finalize": false,
  "blockers": [
    {
      "step": "required_files_read",
      "reason": "Critical files have not been read yet."
    }
  ],
  "next_required_action": "Read required files before validating plan.",
  "history": [
    {
      "tool": "ais_rts.boot_context",
      "timestamp": "string",
      "status": "success | warning | failure"
    }
  ]
}
```

## Agent Usage Pattern

The agent should call this at key points:

- After booting context.
- Before editing.
- Before final response.
- When unsure whether the protocol is complete.

## Validation Rules

The tool should block finalization when:

- Scope was never resolved.
- Required files were never read.
- Plan was never validated.
- Edits occurred outside approved scope.
- Impact analysis was not completed.
- The project index is stale and no warning was acknowledged.

## Failure Modes

Possible failure responses:

- `SESSION_NOT_FOUND`
- `AGENT_NOT_REGISTERED`
- `PROTOCOL_HISTORY_MISSING`
- `STATE_INCONSISTENT`

## Future Extensions

Later versions may support:

- Persistent session audit logs.
- Agent compliance scoring.
- Subagent protocol inheritance tracking.
- IDE status panel.
- CI enforcement.
- Team-level policy reporting.

---

# Recommended Minimum Viable MCP Server

For the first working AIS-RTS MCP server, the minimum useful implementation should include:

1. `ais_rts.boot_context`
2. `ais_rts.resolve_scope`
3. `ais_rts.require_files`
4. `ais_rts.lookup_symbol`
5. `ais_rts.explain_file`
6. `ais_rts.protocol_status`

The validation tools can begin as advisory and become stricter over time:

7. `ais_rts.validate_plan`
8. `ais_rts.validate_edit_scope`
9. `ais_rts.impact_analysis`

---

# Suggested Implementation Phases

## Phase 1: Read-Only Project Intelligence

Build tools that expose project knowledge without enforcing behavior yet.

Tools:

- `boot_context`
- `lookup_symbol`
- `explain_file`
- `resolve_scope`
- `require_files`

Goal:

```text
Help the agent find the right files and understand the project without rescanning everything.
```

## Phase 2: Advisory Protocol Validation

Add tools that warn the agent before it makes mistakes.

Tools:

- `validate_plan`
- `validate_edit_scope`
- `impact_analysis`
- `protocol_status`

Goal:

```text
Make the agent aware when it is skipping required steps or drifting outside scope.
```

## Phase 3: Enforced Workflow Gates

Require the agent to pass protocol gates before editing or finalizing.

Goal:

```text
Move AIS-RTS from helpful context to enforceable project workflow control.
```

## Phase 4: IDE + CI Integration

Connect AIS-RTS to developer tooling.

Targets:

- VS Code extension.
- Cursor integration.
- Claude Code workflow.
- Git hooks.
- CI checks.
- Pull request comments.

Goal:

```text
Make AIS-RTS visible and enforceable outside the chat window.
```

---

# Design Principles

## 1. Context Is Not Enforcement

Instruction files are helpful, but they do not guarantee compliance. AIS-RTS should use MCP tools to make project understanding a required workflow step.

## 2. Scope Before Code

No agent should edit before resolving scope.

## 3. Required Files Before Plans

No plan should be trusted if the agent has not read the critical files.

## 4. Plans Before Edits

The agent should state what it intends to change before making changes.

## 5. Impact Before Completion

The agent should check downstream impact before claiming a task is done.

## 6. Compact Intelligence Beats Raw Context

AIS-RTS should return compressed, structured project intelligence instead of dumping large source files into the model context.

## 7. Progressive Strictness

The system can begin advisory and become stricter as the tools mature.

---

# Open Questions

These questions should be resolved during implementation:

1. Should AIS-RTS maintain per-agent session state?
2. Should protocol compliance be advisory, enforced, or configurable per project?
3. How should AIS-RTS verify that an agent actually read required files?
4. Should the VS Code extension block file edits outside approved scope?
5. Should `validate_edit_scope` inspect actual diffs or only intended file paths?
6. Should `impact_analysis` use static graph data only, or include test/runtime traces?
7. How should stale source maps be detected and refreshed?
8. Should Kùzu be required in v1 or introduced after the JSON source-map layer is stable?
9. Should LSDF remain an input format, or should AIS-RTS use its own canonical source-map contracts first?
10. How should subagent protocol inheritance be represented in session state?

---

# Final Summary

The first AIS-RTS MCP server should expose a compact set of project-intelligence tools that guide AI agents through a safer coding workflow.

The core shift is this:

```text
From: Markdown instructions the model may follow.
To: MCP tools the agent must call to understand, scope, validate, and complete work.
```

These tools form the foundation for making AIS-RTS an active project operating layer for AI-assisted development.
