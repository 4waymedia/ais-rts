# Scope Response Examples

## Purpose

This document provides example scope responses for common AIS-RTS requests.

These examples define the target shape of AI-ready context packets.

## Example 1 — Change Login Flow

### Request

```txt
We need to change the login flow.
```

### Expected Scope Response

```json
{
  "request_id": "req_login_flow_001",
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
  "entrypoints": [
    {
      "endpoint_id": "ep_auth_login",
      "type": "api_route",
      "identifier": "POST /api/auth/login"
    },
    {
      "endpoint_id": "ep_auth_google",
      "type": "api_route",
      "identifier": "POST /api/auth/google"
    }
  ],
  "core_files": [
    {
      "path": "backend/api/auth.py",
      "role": "route",
      "reason": "Defines login and OAuth routes.",
      "source_status": "verified"
    },
    {
      "path": "backend/core/auth_utils.py",
      "role": "helper",
      "reason": "Handles token and cookie behavior.",
      "source_status": "verified"
    },
    {
      "path": "frontend/src/pages/Login.tsx",
      "role": "component",
      "reason": "User-facing login screen.",
      "source_status": "inferred_needs_confirmation"
    },
    {
      "path": "frontend/src/lib/api.ts",
      "role": "api_client",
      "reason": "Controls frontend request behavior and credentials.",
      "source_status": "inferred_needs_confirmation"
    }
  ],
  "core_symbols": [
    {
      "name": "login",
      "symbol_type": "route_handler",
      "reason": "Primary credential login handler."
    },
    {
      "name": "set_auth_cookies",
      "symbol_type": "function",
      "reason": "Controls browser auth persistence."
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
    "COOKIE_DOMAIN",
    "JWT_SECRET"
  ],
  "data_entities": [
    "users",
    "sessions",
    "beta_users"
  ],
  "external_dependencies": [
    "Firebase Admin SDK",
    "JWT library"
  ],
  "likely_impacts": [
    "login",
    "logout",
    "session refresh",
    "protected route access",
    "cookie persistence",
    "CORS behavior"
  ],
  "review_order": [
    "backend auth routes",
    "auth cookie/token helpers",
    "frontend login UI",
    "frontend API client",
    "protected route guard",
    "tests/manual auth flow"
  ],
  "unknowns": [
    "The exact desired login behavior change is not specified."
  ],
  "excluded": [
    {
      "path": "legacy/auth_old.py",
      "reason": "Deprecated or not imported by active auth flow."
    }
  ],
  "validation_suggestions": [
    "Test successful login.",
    "Test invalid login.",
    "Test Google login callback if applicable.",
    "Test logout.",
    "Test protected route access after login.",
    "Test expired token behavior.",
    "Test local dev and production cookie behavior."
  ]
}
```

## Example 2 — Fix Expired JWT Logout

### Request

```txt
Fix expired JWT logout.
```

### Expected Matched Areas

- auth middleware
- token verification
- cookie clearing
- logout route
- frontend logout handler
- frontend auth state
- protected route redirects

### Expected Review Order

```json
[
  "token verification helper",
  "auth middleware or dependency",
  "logout route",
  "cookie clearing helper",
  "frontend logout action",
  "protected route redirect logic"
]
```

## Example 3 — Add Parallel Chapter Enrichment Worker

### Request

```txt
Add an enrichment worker that processes 10 chapters simultaneously.
```

### Expected Scope Response

```json
{
  "request_id": "req_chapter_worker_001",
  "project_id": "proj_example",
  "request_text": "Add an enrichment worker that processes 10 chapters simultaneously.",
  "resolved_intent": {
    "type": "add_feature",
    "feature": "chapter_enrichment_worker",
    "confidence": 0.91
  },
  "matched_features": [
    "chapter_enrichment",
    "worker_processing",
    "queue_processing"
  ],
  "core_files": [
    {
      "path": "automation/enrichment_worker.py",
      "role": "worker",
      "reason": "Likely new orchestration entrypoint."
    },
    {
      "path": "backend/core/chapter_enricher.py",
      "role": "service",
      "reason": "Current chapter enrichment implementation."
    },
    {
      "path": "backend/core/queue_engine.py",
      "role": "queue",
      "reason": "Task execution and status persistence."
    }
  ],
  "core_symbols": [
    {
      "name": "ChapterEnricher",
      "symbol_type": "class",
      "reason": "Current chapter enrichment logic."
    },
    {
      "name": "process_task_by_id",
      "symbol_type": "method",
      "reason": "Likely queue execution entrypoint."
    }
  ],
  "config_keys": [
    "MAX_CONCURRENT_CHAPTERS",
    "COST_LIMIT_USD"
  ],
  "data_entities": [
    "process_queue",
    "video_chapters",
    "token_usage_log"
  ],
  "likely_impacts": [
    "worker scheduling",
    "chapter state updates",
    "retry behavior",
    "token accounting",
    "cost limit enforcement"
  ],
  "review_order": [
    "current CLI enrichment flow",
    "chapter enrichment service",
    "queue engine",
    "token/cost accounting",
    "worker scheduling behavior"
  ],
  "validation_suggestions": [
    "Run a single-video enrichment test.",
    "Confirm no duplicate chapter processing.",
    "Confirm max concurrency is respected.",
    "Confirm failed chapter retry behavior.",
    "Confirm token/cost accounting remains accurate."
  ]
}
```

## Example 4 — Add PDF Source Ingestion

### Request

```txt
Make the upload pipeline support PDFs.
```

### Expected Matched Areas

- upload endpoint
- source item model
- file storage
- document parser
- source type handling
- page anchor system
- frontend upload UI
- viewer routing

### Important Data Entities

```json
[
  "source_items",
  "content_items",
  "documents",
  "anchors",
  "uploads"
]
```

### Likely Impacts

```json
[
  "source ingestion",
  "file validation",
  "storage paths",
  "parser selection",
  "page-level anchors",
  "document viewer",
  "AI extraction pipeline"
]
```

## Example 5 — Add Mermaid Rendering to Supplements

### Request

```txt
Fix Mermaid rendering in supplements.
```

### Expected Matched Areas

- supplement parser
- markdown renderer
- Mermaid block detection
- frontend supplement viewer
- legacy section marker parsing
- diagram validation

### Validation Suggestions

```json
[
  "Test fenced ```mermaid blocks.",
  "Test regular code fences containing graph syntax.",
  "Test legacy Page N Mermaid markers.",
  "Test title lines before Mermaid diagrams.",
  "Test multiple diagrams in one supplement."
]
```

## Example 6 — Update Dashboard Filters

### Request

```txt
Update the dashboard filters.
```

### Expected Matched Areas

- toolbar component
- filter state hook
- URL sync logic
- localStorage persistence
- dashboard page API calls
- backend query parameters

### Likely Impacts

```json
[
  "search query state",
  "date range presets",
  "pagination reset",
  "URL query params",
  "localStorage persistence",
  "backend filter compatibility"
]
```

## Notes on Examples

These examples are target shapes, not hardcoded outputs.

Real scope packets must be generated from verified project metadata wherever possible.

If AIS-RTS has partial coverage, the scope response must clearly label uncertain results.
