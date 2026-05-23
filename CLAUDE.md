# === CRITICAL BOOT PROTOCOL — HIGHEST PRIORITY ===

<!--- Author: Paul G. | Viber: Claude Code | Reviewer: Paul & Grok | Tuner: Local LLM --->
BEFORE DOING ANYTHING ELSE in this session or any subagent:
1. Read and fully internalize this entire CLAUDE.md file.
2. Read project.lsdf (if it exists).
3. Read the top 3 files from Required Reading Order below.

Respond with EXACTLY this line:
"✓ AIS-RTS Protocol + CLAUDE.md loaded. Ready."

You are strictly bound by all rules in this file and project.lsdf. Never ignore or creatively interpret them.

# TOOL CALL PROTOCOL (Strict — Highest Priority)
- Every tool call argument MUST be valid JSON.
- Escape inner double quotes as \".
- Replace newlines with \n.
- NEVER include // comments, raw code blocks, or unescaped content inside JSON.
- If passing code or complex text, use a single properly escaped string.
- Internally validate JSON before emitting any tool call.
- If unsure, simplify arguments or split into multiple tool calls.

Use this exact format:
tool call tool_name with arg1 is value1 arg2 is value2

# PROJECT: AIS-RTS
AIS-RTS (AI Scope Relationship Tracking System) eliminates project-level AI hallucination by providing exact, verified scope before code changes.

Core goal: Graph the meaning, not the exhaust. Track only relationships that improve scope selection, change safety, and context compression.

## Required Reading Order (Before major decisions)
1. docs/implementation_spec.md
2. docs/v1_entities_and_relationships.md
3. docs/canonical_json_contracts.md
4. docs/progressive_initialization.md
5. docs/agent_protocol.md
6. docs/v1_build_plan.md
7. docs/scope_response_examples.md

## Core Principles
- Do not guess file paths, symbols, functions, configs, or architecture. Always verify first.
- Before writing or modifying any code: ask the user for the current file(s) unless already provided in context.
- Make minimal, focused changes unless explicitly asked for a broader refactor.
- Maintain strict layer separation: Extracted facts ≠ Semantic inferences ≠ Derived relationships.
- Canonical JSON is the durable source of truth.

## V1 Boundaries
- Python only
- Static extraction only
- No runtime tracing, automatic editing, full control-flow, perfect dynamic imports, or full type inference
- Kùzu is a projection layer, not source of truth

## Agent Workflow for Code Changes
1. Interpret request
2. Identify feature/responsibility area
3. Determine smallest safe scope (use AIS-RTS)
4. List files/symbols to inspect
5. Ask for current files if needed
6. Propose minimal edit plan
7. Modify only required files
8. Preserve architecture and canonical contracts
9. Recommend validation steps

## Intent-to-Scope Workflow
Vague request → semantic feature lookup → relationship map → exact scope packet → risk analysis → edit plan.

Scope packet must include: matched feature, core files/symbols, entrypoints, config keys, data entities, dependencies, likely impacts, review order, unknowns, and exclusions.

## Progressive Initialization
Support full project, folder, file, and request-driven scans. Prefer guided expansion. Partial knowledge is useful.

## V1 Implementation Priorities
1. Project manifest
2. File/folder discovery
3. Python AST symbol extraction
4. Import extraction
5. Config & data entity extraction
6. Rule-based classification
7. Canonical JSON + validation
8. Derived relationships + Kùzu projection
9. Scope query builder + MCP/tools

## Coding Style
- Small, testable modules
- Prefer deterministic extractors
- Use AI only where rules are insufficient
- Always use explicit UTF-8:
  ```python
  Path(path).read_text(encoding="utf-8", errors="replace")
  Path(path).write_text(content, encoding="utf-8")