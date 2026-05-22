# Agent Protocol

## Purpose

This document defines how AI coding agents should use AIS-RTS.

AIS-RTS exists to prevent project-level hallucination. Agents should use it to resolve scope before editing code.

## Core Agent Rule

Do not start with code edits.

Start with scope.

```txt
request
→ resolve scope
→ inspect exact files
→ plan minimal change
→ edit
→ validate
```

## Required Behavior

When a user asks for a change, the agent must:

1. Interpret the request.
2. Ask AIS-RTS for a scope packet when available.
3. Review the returned files, symbols, configs, entities, and risks.
4. Inspect the relevant source files.
5. Ask for missing current files if they are not available.
6. Propose the minimal safe edit.
7. Modify only the files required.
8. Provide validation steps.

## What Agents Must Avoid

Agents must not:

- invent file paths
- invent class names
- invent function names
- invent parameters
- invent config keys
- assume route names
- assume database table names
- edit unrelated files
- perform broad refactors unless requested
- collapse canonical data layers
- treat inferred semantic labels as verified facts

## Scope Packet First

For a request such as:

```txt
Fix expired JWT logout.
```

The agent should not randomly search every auth-related file.

It should request a scope packet that identifies:

- auth routes
- cookie helpers
- JWT helpers
- frontend logout behavior
- session validation
- CORS/cookie config
- affected tests

## Recommended Agent Response Pattern

When the scope packet is available, the agent should summarize it before editing.

Example:

```txt
AIS-RTS resolved this as an authentication/session issue. The primary files appear to be backend auth routes, auth cookie helpers, and the frontend logout flow. The highest-risk dependencies are JWT validation and cookie clearing. I will inspect those files first before proposing edits.
```

## Source Inspection Requirement

A scope packet tells the agent where to look. It does not replace source inspection.

Before changing code, the agent should inspect the current source for:

- actual function signatures
- current logic
- existing error handling
- existing tests
- current config names
- nearby conventions

## Current File Requirement

Before writing or modifying code, the agent should ask the user to provide the current file or files unless they are already available in the current context.

This prevents stale edits and invented code.

## Edit Plan Requirement

Before making changes, the agent should state:

- files to change
- symbols to change
- reason for each change
- expected side effects
- validation steps

## Minimal Scope Rule

Prefer the smallest safe change.

A broad refactor is only allowed when explicitly requested or when the existing architecture makes a narrow fix unsafe.

## Verified vs Inferred Language

Agents should use precise language:

- “Verified from source”
- “Extracted from canonical metadata”
- “Inferred from semantic classification”
- “Derived from dependency relationship”
- “Low confidence”
- “Needs source confirmation”

## Handling Partial AIS-RTS Knowledge

Partial project intelligence is still useful.

If AIS-RTS has only scanned part of the repo, the agent should:

1. Use the available scope packet.
2. Note coverage limits.
3. Suggest targeted expansion.
4. Avoid claiming full-project certainty.

## Guided Expansion

When scope confidence is low, the agent should request or recommend guided expansion.

Example:

```txt
AIS-RTS found the auth route file and cookie helper, but frontend route guard coverage is missing. Recommended next scan target: frontend/src/router or frontend/src/components/auth.
```

## Validation Checklist

After code changes, the agent should recommend relevant checks:

- run unit tests
- run type checks
- run linting
- run extraction/contract validation
- regenerate source maps
- rebuild graph projection
- query scope again if relationships changed

## Final Summary

Agents should treat AIS-RTS as the project nervous system. The agent brings reasoning and implementation ability; AIS-RTS provides verified project structure, relationship context, and scope discipline.
