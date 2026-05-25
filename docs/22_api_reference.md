# AIS-RTS API Reference

## Overview

AIS-RTS exposes its functionality through four interfaces:
1. **CLI** — `ais-rts` command-line tool
2. **MCP** — Model Context Protocol server (9 tools)
3. **Graph API** — Kùzu Cypher queries (advanced)
4. **Webhook Server** — HTTP webhook for GitHub/GitLab/Bitbucket push events (Phase 22)
5. **Frontend API** — `/api/ais-rts/graph` endpoint for the Cytoscape.js graph viewer

## MCP Tools

All MCP tools are available through the `ais-rts` MCP server running on stdio.

### `ais_rts_boot_context`
Load project manifest, protocol rules, and tool index.

**Input:**
```json
{
  "project_root": "string | optional",
  "include_protocol": true,
  "include_tool_index": true
}
```

**Output:**
```json
{
  "project": {"name": "string", "root": "string", "language_stack": ["string"]},
  "context": {"graph_status": "available | missing", "index_status": "fresh | stale"},
  "protocol": {"must_resolve_scope_before_editing": true, ...},
  "available_tools": ["ais_rts_boot_context", "ais_rts_resolve_scope", ...],
  "status": "ready | degraded | blocked"
}
```

### `ais_rts_resolve_scope`
Convert natural language into a structured scope map.

**Input:**
```json
{
  "user_request": "refactor the auth layer",
  "max_results": 25,
  "include_tests": true,
  "include_dependencies": true
}
```

**Output:**
```json
{
  "request_summary": "refactor the auth layer",
  "intent_type": "modify_existing_feature",
  "confidence": 0.85,
  "scope": {
    "primary_files": [{"file_id": "...", "reason": "...", "confidence": 0.8}],
    "secondary_files": [...],
    "symbols": [...],
    "routes": [...],
    "configs": [...],
    "database_entities": [...]
  },
  "change_zones": [{"zone": "feature_auth", "allowed": true}],
  "risks": [],
  "blocked": false
}
```

### `ais_rts_require_files`
Return files the agent must read before editing.

**Input:**
```json
{
  "user_request": "string",
  "candidate_files": ["optional", "list"],
  "include_tests": true,
  "include_configs": true
}
```

**Output:**
```json
{
  "required_files": [{"file_id": "...", "reason": "...", "read_depth": "full", "priority": "critical"}],
  "optional_files": [...],
  "do_not_edit_files": [{"file_id": "...", "reason": "Not in resolved scope"}],
  "blocked": false
}
```

### `ais_rts_validate_plan`
Check whether a proposed plan matches resolved scope.

**Input:**
```json
{
  "plan_summary": "string",
  "files_to_read": ["..."],
  "files_to_edit": ["..."],
  "symbols_to_modify": ["..."],
  "strictness": "standard | advisory | strict"
}
```

**Output:**
```json
{
  "status": "approved | needs_revision | blocked",
  "score": 0.8,
  "out_of_scope_items": [{"item": "...", "reason": "...", "severity": "medium"}],
  "missing_items": [{"item": "...", "reason": "Core file not in proposed reading list"}]
}
```

### `ais_rts_validate_edit_scope`
Check whether intended edits stay within approved boundary.

**Input:**
```json
{
  "intended_edits": [{"path": "...", "operation": "update", "symbols": ["..."], "reason": "..."}],
  "strictness": "standard"
}
```

**Output:**
```json
{
  "status": "approved | blocked",
  "approved_edits": [{"path": "...", "operation": "update"}],
  "blocked_edits": [{"path": "...", "reason": "Destructive operation blocked", "severity": "critical"}]
}
```

### `ais_rts_lookup_symbol`
Find functions, classes, routes, config keys, or tables.

**Input:**
```json
{
  "query": "AuthService",
  "kind": "any | function | class | route | config | table",
  "limit": 20,
  "include_references": true
}
```

**Output:**
```json
{
  "matches": [{"name": "AuthService", "kind": "class", "path": "...", "signature": "...", "confidence": 0.9}],
  "ambiguous": false
}
```

### `ais_rts_explain_file`
Return a compact semantic summary of a file.

**Input:**
```json
{
  "path": "src/scope/scope_engine.py",
  "detail_level": "standard",
  "include_symbols": true,
  "include_dependencies": true
}
```

**Output:**
```json
{
  "path": "...",
  "summary": "...",
  "responsibilities": ["scope_resolution"],
  "exports": [{"name": "ScopeResolver", "kind": "class", "signature": "..."}],
  "must_read_full_file_before_editing": true
}
```

### `ais_rts_impact_analysis`
Identify what may break from planned changes.

**Input:**
```json
{
  "changed_files": ["src/scope/scope_engine.py"],
  "include_transitive": true,
  "max_depth": 2
}
```

**Output:**
```json
{
  "changed_files": ["src/scope/scope_engine.py"],
  "impacted_files": ["...", "..."],
  "affected_symbols": ["..."],
  "affected_entities": ["..."],
  "affected_configs": ["..."],
  "summary": "Changing 1 file may impact 7 other files...",
  "risks": [{"risk": "Changes affect 7 downstream files", "severity": "medium"}]
}
```

### `ais_rts_protocol_status`
Confirm which required protocol steps are complete.

**Input:**
```json
{
  "steps_completed": ["boot_context", "resolve_scope", "require_files"]
}
```

**Output:**
```json
{
  "protocol_complete": false,
  "completed_steps": ["boot_context", "resolve_scope", "require_files"],
  "missing_steps": ["validate_plan", "validate_edit_scope", "impact_analysis"],
  "recommendations": ["Call ais_rts_validate_plan before proceeding"]
}
```

## CLI Reference

| Command | Flags | Description |
|---------|-------|-------------|
| `ais-rts analyze` | `--data-root DIR` | Full extraction pipeline |
| `ais-rts scope "query"` | `--verbose`, `--format json\|text\|md` | Resolve scope |
| `ais-rts init` | `--mode file\|folder\|request`, `--depth N` | Progressive init |
| `ais-rts project` | `--data-root DIR` | Build Kùzu graph |
| `ais-rts status` | — | Health dashboard |
| `ais-rts clean` | `--tier 1\|2\|3`, `--dry-run`, `--yes` | Cleanup |
| `ais-rts dashboard` | `--port N` | Start dashboard |
| `ais-rts search "query"` | `--db-path PATH`, `--limit N` | Semantic search |
| `ais-rts projects` | `[list\|register]`, `--root`, `--name` | Project registry |
| `ais-rts analyze --incremental` | — | Incremental extraction (changed files only) |
| `ais-rts webhook` | `--port N`, `--bind ADDR` | Start git webhook server |
| `ais-rts webhook --trigger` | `--full` | Trigger pipeline via webhook (sync) |
| `ais-rts install-hook` | — | Git pre-commit |
| `ais-rts uninstall-hook` | — | Remove hook |

## Webhook Server API

The webhook server (`ais-rts webhook`) exposes a lightweight HTTP API for CI/CD and git integration.

**Default:** `http://127.0.0.1:8099`

### `GET /health`
Returns server status and system info.

```json
{
  "service": "AIS-RTS Webhook Server",
  "version": "1.0",
  "status": "running",
  "pipeline_running": false,
  "data_root": "data",
  "graph_exists": true,
  "secret_configured": true,
  "timestamp": "2026-05-24T13:00:00Z"
}
```

### `GET /events`
Returns the last 20 webhook events.

### `POST /webhook` (or `/github`, `/gitlab`, `/bitbucket`)
Accepts push webhook payloads from GitHub, GitLab, or Bitbucket. Triggers incremental extraction if any pushed commits touch relevant project files.

**GitHub:** Requires `X-Hub-Signature-256: sha256=<hmac>` header  
**GitLab:** Requires `X-Gitlab-Token: <token>` header  
**Bitbucket:** Requires `X-Hub-Signature: sha256=<hmac>` header  

Set `AIS_RTS_WEBHOOK_SECRET` to enable verification. Default bind is `127.0.0.1` for safety.

### `POST /trigger`
Manual trigger endpoint. Requires `Authorization: Bearer <secret>` header (or `?token=` query param) when a secret is configured.

```bash
curl -X POST http://localhost:8099/trigger \
  -H "Authorization: Bearer $AIS_RTS_WEBHOOK_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"incremental": true}'
```

## Frontend Graph API

### `GET /api/ais-rts/graph?limit=200`
Returns Kùzu graph data formatted for Cytoscape.js visualization. Used by the Graph Viewer dashboard page.

**Response:**
```json
{
  "nodes": [
    {"data": {"id": "c929...", "label": "scope_engine.py", "type": "File", "fileType": ".py"}},
    {"data": {"id": "sym_...", "label": "ScopeResolver", "type": "Symbol", "fileType": "class"}}
  ],
  "edges": [
    {"data": {"id": "c929-DEFINES-sym_...", "source": "c929...", "target": "sym_...", "label": "DEFINES"}}
  ],
  "stats": {
    "totalNodes": 531,
    "totalEdges": 852,
    "nodeTypes": {"File": 48, "Symbol": 299, ...},
    "edgeTypes": {"DEFINES": 299, "LIKELY_IMPACTS": 31, ...}
  }
}
```

Falls back gracefully when Kùzu is not installed or the graph is empty.

## Graph API (Kùzu Cypher)

For advanced users, the Kùzu graph can be queried directly:

```cypher
-- Find files belonging to a feature
MATCH (f:File)-[:BELONGS_TO_FEATURE]->(feat:Feature)
WHERE feat.id = 'feat_data_modeling'
RETURN f.id, f.path

-- Find all symbols in a file
MATCH (f:File)-[:DEFINES]->(sym:Symbol)
WHERE f.path = 'src/scope/scope_engine.py'
RETURN sym.name, sym.symbol_type

-- Find downstream impacts
MATCH (f:File)-[:LIKELY_IMPACTS]->(target:File)
WHERE f.id = 'c92904434eff1ea8'
RETURN target.id

-- Find files that share a data entity
MATCH (f1:File)-[:USES_ENTITY]->(de:DataEntity)<-[:USES_ENTITY]-(f2:File)
WHERE f1.id <> f2.id
RETURN DISTINCT f1.id, f2.id, de.id
LIMIT 20
```

## OpenAPI / Swagger (Planned)

The MCP server will eventually expose a REST API endpoint with OpenAPI 3.0 specification
for integration with API tools and Swagger UI documentation.

```yaml
openapi: 3.0.0
info:
  title: AIS-RTS API
  version: 1.0.0
paths:
  /api/scope:
    post:
      summary: Resolve scope from natural language
      requestBody:
        content:
          application/json:
            schema:
              type: object
              properties:
                query: { type: string }
      responses:
        200:
          description: Scope packet
  /api/status:
    get:
      summary: Project health
      responses:
        200:
          description: Status dashboard