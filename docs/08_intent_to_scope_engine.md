# Intent-to-Scope Engine

## Purpose

The Intent-to-Scope Engine is the core product behavior of AIS-RTS.

Its job is to convert vague human development intent into an exact, verified, dependency-aware code scope that an AI coding agent can safely act on.

The user should not need to know where a feature lives. The system should identify the relevant project areas, declare exact code references, and explain why each item matters.

## Core Idea

A user may say:

```txt
We need to change the login flow.
```

That request is vague to a codebase, but meaningful to a human.

AIS-RTS should resolve that request into:

- matched feature areas
- exact source files
- exact symbols
- entrypoints
- dependencies
- config keys
- data entities
- frontend surfaces
- backend surfaces
- tests
- known risks
- recommended read order
- excluded or deprecated areas

## Why This Matters

Most AI coding failures come from wrong scope.

Common failures include:

- wrong file
- wrong function name
- wrong class name
- wrong parameter assumption
- wrong dependency assumption
- wrong side-effect assumption
- wrong edit surface
- missed related config or data entity

AIS-RTS reduces these failures by forcing a scope resolution step before code modification.

## Intent-to-Scope Flow

```txt
Human intent
→ Request interpretation
→ Semantic feature lookup
→ Code relationship map
→ Exact scope declaration
→ Dependency and risk analysis
→ Agent edit plan
→ Validation checklist
```

## MCP Role

In an AI coding workflow, the MCP server should send the user's request through AIS-RTS before code editing begins.

Example:

```txt
User request:
"We need to change the login flow."

MCP action:
resolve_scope("We need to change the login flow.")

AIS-RTS action:
Find features, files, symbols, dependencies, configs, entities, and workflows related to login/auth/session behavior.

Returned result:
A compact scope packet that the coding agent uses as its starting context.
```

## Request Interpretation

AIS-RTS should classify request intent before searching.

Suggested request types:

- `modify_existing_feature`
- `fix_bug`
- `add_feature`
- `refactor`
- `trace_behavior`
- `explain_feature`
- `identify_impact`
- `find_entrypoints`
- `validate_scope`

Example:

```json
{
  "request_text": "We need to change the login flow.",
  "intent_type": "modify_existing_feature",
  "topic": "login flow",
  "likely_feature_keywords": ["login", "auth", "authentication", "session", "oauth", "cookies"],
  "needs_scope_packet": true
}
```

## Semantic Lookup Sources

AIS-RTS should use multiple sources to resolve intent:

1. Feature records
2. Responsibility records
3. File semantic records
4. Symbol semantic records
5. Endpoint records
6. Config key names
7. Data entity names
8. Import and dependency relationships
9. Vector/semantic search, if available
10. Past scope responses, if available

## Scope Packet Requirements

A scope packet should include enough context for an AI agent to understand what to inspect without flooding it with source code.

Recommended fields:

```json
{
  "request_id": "req_001",
  "project_id": "proj_ais_rts",
  "request_text": "We need to change the login flow.",
  "resolved_intent": {
    "type": "modify_existing_feature",
    "feature": "authentication_login",
    "confidence": 0.92
  },
  "matched_features": [],
  "core_files": [],
  "core_symbols": [],
  "entrypoints": [],
  "config_keys": [],
  "data_entities": [],
  "external_dependencies": [],
  "likely_impacts": [],
  "related_flows": [],
  "recommended_review_order": [],
  "unknowns": [],
  "excluded": [],
  "validation_suggestions": []
}
```

## Example: Login Flow

```json
{
  "request_id": "req_login_001",
  "project_id": "proj_example",
  "request_text": "We need to change the login flow.",
  "resolved_intent": {
    "type": "modify_existing_feature",
    "feature": "authentication_login",
    "confidence": 0.94
  },
  "matched_features": [
    "authentication",
    "login",
    "session_management"
  ],
  "core_files": [
    {
      "path": "backend/api/auth.py",
      "role": "backend auth routes",
      "reason": "Defines login and OAuth-related endpoints.",
      "risk": "high"
    },
    {
      "path": "backend/core/auth_utils.py",
      "role": "auth helper logic",
      "reason": "Creates, verifies, and clears auth tokens/cookies.",
      "risk": "high"
    },
    {
      "path": "frontend/src/pages/Login.tsx",
      "role": "login UI",
      "reason": "User-facing login screen.",
      "risk": "medium"
    },
    {
      "path": "frontend/src/lib/api.ts",
      "role": "frontend API client",
      "reason": "Controls request credentials and API behavior.",
      "risk": "medium"
    }
  ],
  "core_symbols": [
    {
      "name": "login",
      "symbol_type": "route_handler",
      "reason": "Primary login endpoint."
    },
    {
      "name": "set_auth_cookies",
      "symbol_type": "function",
      "reason": "Controls cookie persistence."
    },
    {
      "name": "clear_auth_cookies",
      "symbol_type": "function",
      "reason": "Controls logout/session clearing."
    }
  ],
  "config_keys": [
    "FRONTEND_ORIGINS",
    "DEV_ALLOW_INSECURE_COOKIES",
    "JWT_SECRET",
    "COOKIE_DOMAIN"
  ],
  "data_entities": [
    "users",
    "beta_users",
    "sessions"
  ],
  "external_dependencies": [
    "Firebase Admin SDK",
    "JWT library"
  ],
  "likely_impacts": [
    "login behavior",
    "logout behavior",
    "session refresh",
    "protected route access",
    "CORS behavior",
    "cookie behavior"
  ],
  "related_flows": [
    "logout",
    "session refresh",
    "Google OAuth callback",
    "beta approval check",
    "protected route guard"
  ],
  "recommended_review_order": [
    "backend auth routes",
    "auth cookie/token helpers",
    "frontend login page",
    "frontend API client",
    "route guards",
    "tests or manual auth validation"
  ],
  "unknowns": [
    "Exact requested login behavior has not been specified."
  ],
  "excluded": [
    {
      "path": "legacy/auth_old.py",
      "reason": "Deprecated or not currently imported."
    }
  ],
  "validation_suggestions": [
    "Test login success.",
    "Test invalid login.",
    "Test logout.",
    "Test protected route access.",
    "Test local dev cookie behavior.",
    "Test production cookie behavior."
  ]
}
```

## Ranking Signals

AIS-RTS should rank scope candidates using:

- direct feature match
- direct responsibility match
- endpoint proximity
- symbol centrality
- import relationship strength
- call relationship strength
- config coupling
- data entity coupling
- workflow adjacency
- file role importance
- recent change relevance, if available

## Exclusions Are Required

Scope packets should identify what not to touch when possible.

This prevents agents from editing deprecated, legacy, generated, unrelated, or low-confidence files.

Example:

```json
{
  "path": "legacy/auth_old.py",
  "reason": "Deprecated. No active imports detected.",
  "confidence": 0.83
}
```

## Output Discipline

AIS-RTS must clearly label:

- verified facts
- inferred semantic matches
- derived relationships
- uncertain or low-confidence results

The AI agent should never treat inferred relationships as verified source truth unless they are confirmed by extraction or source inspection.

## Final Summary

The Intent-to-Scope Engine is the bridge between human language and codebase reality. It lets a user describe what they want in natural language while AIS-RTS identifies the exact code references, dependencies, risks, and validation path needed for safe AI-assisted development.
