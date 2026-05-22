# AIS-RTS MCP Server Enforcement Model

## Purpose

This document explains why AIS-RTS should run as an MCP server instead of relying only on `CLAUDE.md`, LSDF files, project instructions, or prompt-based protocols.

The core issue is simple:

> LLM instruction files are context, not enforcement.

Claude, Cursor, and other AI coding agents can be given strong instructions, but those instructions are still interpreted probabilistically. They may be followed, partially followed, skipped, diluted, or lost when subagents are spawned.

AIS-RTS should therefore operate as an active tool-mediated control layer that agents must call before planning, editing, or validating code changes.

---

## Problem

Current AI coding workflows often depend on files such as:

- `CLAUDE.md`
- `project.lsdf`
- `README.md`
- `.cursor/rules`
- internal prompt instructions
- project-specific style guides
- repo maps or compressed source maps

These files are useful, but they are passive. They rely on the model remembering and obeying them.

The observed failure mode is that the model may ignore, skip, or underweight the protocol even when the instructions are present.

---

## Observed Failure Modes

### 1. Instruction Files May Not Load

Some AI coding tools only load instruction files from the current working directory or parent directories. If the file is nested deeper in the repository, it may not be loaded at session start.

This means a valid protocol file can exist but still be invisible to the active agent.

### 2. Long Instruction Files Lose Adherence

Large instruction files consume context and reduce practical adherence. Critical rules buried deep in a long file may receive less attention than rules at the top.

This creates a “context dilution” problem.

### 3. Subagents May Not Inherit Protocol

Subagents, task agents, or spawned workers may have isolated context windows. Even if the main agent reads the project protocol, a subagent may not inherit it automatically.

This is especially dangerous for AIS-RTS because subagents may perform search, planning, or code modification without following the required LSDF/source-map protocol.

### 4. Instructions Are Treated as Guidance

The biggest architectural issue is that models treat instruction files as context. They are not hard execution rules, permission gates, or validation checks.

A model can appear compliant while still failing to perform the required steps.

### 5. Agents May Edit Before Scope Resolution

Without a tool-enforced workflow, agents may jump directly into source files, infer structure incorrectly, or modify files before resolving:

- relevant files
- dependent symbols
- config access
- routes
- data models
- side effects
- impact boundaries

This is the exact class of error AIS-RTS is designed to prevent.

---

## Core Principle

AIS-RTS should move project intelligence from passive documentation to active tool-mediated workflow control.

The system should not depend on this pattern:

```text
Instruction file → agent may follow → agent edits code
```

AIS-RTS should enforce this pattern:

```text
User request
  ↓
Agent calls AIS-RTS MCP tool
  ↓
AIS-RTS resolves project scope
  ↓
AIS-RTS returns required files, symbols, constraints, and risks
  ↓
Agent proposes a plan
  ↓
AIS-RTS validates the plan
  ↓
Agent edits only approved scope
  ↓
AIS-RTS validates impact
```

The shift is:

> From prompt obedience to tool-enforced project intelligence.

---

## Why MCP Is the Right Layer

The Model Context Protocol allows AIS-RTS to expose structured project intelligence as callable tools.

Instead of hoping the model remembers the project map, the model can be required to ask AIS-RTS for the project map.

Instead of hoping the model follows scope rules, AIS-RTS can return explicit boundaries.

Instead of hoping a subagent inherits memory, every agent or subagent can call the same MCP tools.

MCP turns AIS-RTS into a first-class operational layer.

---

## AIS-RTS MCP Server Responsibilities

The AIS-RTS MCP server should own and expose:

### 1. Boot Context

Load the active project identity, source-map layer, instruction summary, protocol requirements, and current repo state.

### 2. Scope Resolution

Given a user request, determine the likely change area:

- files
- folders
- symbols
- functions
- classes
- routes
- configs
- database tables
- components
- tests
- dependencies

### 3. Required File Discovery

Return the exact files the agent must inspect before modifying code.

### 4. Symbol Lookup

Find definitions and references for functions, classes, components, routes, schemas, config keys, and database entities.

### 5. Edit Boundary Validation

Determine whether proposed edits are inside or outside the approved scope.

### 6. Plan Validation

Review an agent’s proposed plan against the resolved scope and known project constraints.

### 7. Impact Analysis

Identify what may break if a file, symbol, route, config, or schema changes.

### 8. Protocol Status

Track whether the agent has completed the required workflow steps before editing or finalizing.

---

## Proposed MCP Tools

### `ais_rts.boot_context`

Loads the active AIS-RTS project context.

**Input**

```json
{
  "project_root": "/path/to/project"
}
```

**Output**

```json
{
  "project_name": "ais-rts",
  "protocol_loaded": true,
  "source_map_loaded": true,
  "required_next_step": "resolve_scope"
}
```

---

### `ais_rts.resolve_scope`

Resolves the files, symbols, and systems relevant to a user request.

**Input**

```json
{
  "request": "Build a user dashboard"
}
```

**Output**

```json
{
  "scope_id": "scope_001",
  "likely_files": [],
  "required_files": [],
  "related_symbols": [],
  "risk_notes": [],
  "recommended_plan_steps": []
}
```

---

### `ais_rts.require_files`

Returns the required reading list before editing.

**Input**

```json
{
  "scope_id": "scope_001"
}
```

**Output**

```json
{
  "must_read": [],
  "should_read": [],
  "do_not_edit_without_approval": []
}
```

---

### `ais_rts.lookup_symbol`

Finds a symbol and returns compact intelligence about it.

**Input**

```json
{
  "symbol": "UserDashboard"
}
```

**Output**

```json
{
  "symbol": "UserDashboard",
  "type": "component",
  "defined_in": "src/components/UserDashboard.tsx",
  "references": [],
  "dependencies": [],
  "summary": ""
}
```

---

### `ais_rts.explain_file`

Returns a compact semantic summary of a file.

**Input**

```json
{
  "file_path": "src/api/users.ts"
}
```

**Output**

```json
{
  "file_path": "src/api/users.ts",
  "purpose": "",
  "exports": [],
  "imports": [],
  "routes": [],
  "dependencies": [],
  "risks": []
}
```

---

### `ais_rts.validate_plan`

Checks whether an agent’s plan matches the resolved scope.

**Input**

```json
{
  "scope_id": "scope_001",
  "plan": [
    "Modify src/pages/Dashboard.tsx",
    "Add dashboard API call"
  ]
}
```

**Output**

```json
{
  "valid": true,
  "warnings": [],
  "missing_required_files": [],
  "out_of_scope_steps": []
}
```

---

### `ais_rts.validate_edit_scope`

Checks whether a proposed file edit is allowed.

**Input**

```json
{
  "scope_id": "scope_001",
  "files_to_edit": [
    "src/pages/Dashboard.tsx"
  ]
}
```

**Output**

```json
{
  "allowed": true,
  "approved_files": [],
  "blocked_files": [],
  "reason": ""
}
```

---

### `ais_rts.impact_analysis`

Analyzes possible downstream effects of a planned or completed change.

**Input**

```json
{
  "changed_files": [
    "src/pages/Dashboard.tsx"
  ]
}
```

**Output**

```json
{
  "impacted_files": [],
  "impacted_symbols": [],
  "tests_to_run": [],
  "risk_level": "low",
  "notes": []
}
```

---

### `ais_rts.protocol_status`

Reports whether required pre-edit workflow steps were completed.

**Input**

```json
{
  "session_id": "current"
}
```

**Output**

```json
{
  "boot_context_called": true,
  "scope_resolved": true,
  "required_files_returned": true,
  "plan_validated": false,
  "edit_permission": false
}
```

---

## Required Agent Workflow

Every AI coding agent using AIS-RTS should follow this workflow:

1. Call `ais_rts.boot_context`
2. Call `ais_rts.resolve_scope`
3. Call `ais_rts.require_files`
4. Read the required files
5. Propose a change plan
6. Call `ais_rts.validate_plan`
7. Edit only approved files
8. Call `ais_rts.impact_analysis`
9. Report changes, risks, and validation results

The agent should not edit files before scope resolution and plan validation are complete.

---

## Subagent Rule

Any subagent, task agent, or delegated worker must call AIS-RTS directly.

The parent agent should not assume memory inheritance.

Required subagent startup flow:

```text
Subagent starts
  ↓
Call ais_rts.boot_context
  ↓
Call ais_rts.resolve_scope or receive scope_id
  ↓
Call ais_rts.require_files
  ↓
Proceed only inside approved scope
```

This prevents subagents from bypassing the project protocol.

---

## Why This Beats `CLAUDE.md` Alone

`CLAUDE.md` can instruct.

AIS-RTS MCP can operationalize.

`CLAUDE.md` can say:

```text
Read project.lsdf before editing.
```

AIS-RTS MCP can require:

```text
No edit scope is approved until boot_context and resolve_scope have completed.
```

`CLAUDE.md` can say:

```text
Do not edit unrelated files.
```

AIS-RTS MCP can return:

```json
{
  "allowed": false,
  "blocked_files": ["src/auth/session.ts"],
  "reason": "File is outside approved dashboard scope."
}
```

This is the difference between passive instruction and active control.

---

## Relationship to LSDF and Source Maps

LSDF or AIS-RTS source maps remain valuable, but they should become data inputs to the MCP server rather than standalone instruction files.

The ideal stack is:

```text
Canonical JSON contracts
  ↓
AIS-RTS compact source map
  ↓
Graph projection / Kùzu
  ↓
Optional vector layer
  ↓
AIS-RTS MCP server
  ↓
AI coding agent
```

The agent does not need to manually remember the entire source map. It queries AIS-RTS when needed.

---

## Relationship to VS Code / Cursor Extensions

A VS Code or Cursor extension can use the same AIS-RTS server.

The extension can:

- show live scope summaries
- warn when a file is outside the active scope
- display related symbols
- expose project health status
- show agent-required files
- surface impact analysis before save or commit
- connect Claude, Cursor, or other agents to the same intelligence layer

This keeps AIS-RTS independent of any single AI provider.

---

## Future Enforcement Layers

AIS-RTS can eventually support stronger validation through:

- pre-edit approval gates
- pre-commit hooks
- CI validation
- diff analysis
- test recommendation
- route impact checks
- schema compatibility checks
- dependency graph checks
- generated changelogs
- semantic drift detection
- stale source-map detection

The long-term goal is not only to guide agents, but to make project-aware development safer, faster, and more reliable.

---

## Summary

The failure of Claude or another AI agent to consistently follow `CLAUDE.md` or LSDF instructions is not a minor inconvenience. It reveals the core architectural need for AIS-RTS.

AI agents need more than instructions.

They need a live project intelligence system that can answer:

- What is this request really touching?
- Which files matter?
- Which symbols matter?
- What should not be edited?
- What might break?
- Has the agent followed the required process?

That is the role of AIS-RTS as an MCP server.

The final principle:

> Do not rely on the model to remember the protocol. Give the model a tool that enforces the protocol.
