# AIS-RTS Semantic Search Guide

## What is Semantic Search in AIS-RTS?

Semantic search resolves a natural language query into a verified scope packet
by traversing the Kùzu graph projection. Unlike grep or regex search, semantic
search understands project structure — it finds files by feature membership,
responsibility labels, symbol names, and relationship proximity to the query.

## How It Works

1. **Intent Classification** — The query is classified into one of: `modify_existing_feature`,
   `add_feature`, `fix_bug`, or `trace_behavior`. Regex patterns + keyword dictionaries
   determine the intent type.

2. **Entity Extraction** — File paths (`src/scope/scope_engine.py`), class names
   (`AuthService`), and config keys (`DATABASE_URL`) are extracted from the query text.

3. **Strategy Routing** — The query is routed to the optimal search strategy:
   - `file_lookup` — Query mentions a specific file path (score 0.95)
   - `symbol_search` — Query mentions class or config names (score 0.70)
   - `feature_match` — Intent is `modify_existing_feature` (score 0.80)
   - `keyword_fallback` — Fallback CONTAINS search (score 0.50)

4. **Graph Traversal** — Cypher queries run against the Kùzu graph:
   ```cypher
   MATCH (f:File)-[:BELONGS_TO_FEATURE]->(feat:Feature)
   WHERE feat.id = 'feat_auth' RETURN f.id
   ```

5. **Scope Packet Assembly** — Results are compiled into a structured packet with
   core files, symbols, endpoints, config keys, data entities, and likely impacts.

## CLI Usage

### Basic Search
```bash
ais-rts search "refactor the auth layer"
```

Output:
```
🔍 Search: "refactor the auth layer"
   Intent: modify_existing_feature
   Found: 6 files, 79 symbols

  📄 ff4d7b29ab847a91  [feat_api_layer] [resp_business_logic]
  📄 c92904434eff1ea8  [feat_data_modeling] [resp_business_logic]
  ...

  ⚙️ Config Keys: API_KEY, DEBUG
  🗄️ Data Entities: 26 entities
```

### Verbose Search
```bash
ais-rts scope "add user login endpoint" --verbose --format text
```

Shows full intent breakdown, entity extraction, strategy routing, and detailed
file listings with features and responsibility labels.

### Format Options
```bash
ais-rts scope "fix bug in auth" --format json      # Machine-readable
ais-rts scope "fix bug in auth" --format text      # Human-readable
ais-rts scope "fix bug in auth" --format markdown  # Documentation-ready
```

## MCP Tool Equivalent

The MCP server exposes `ais_rts_resolve_scope` and `ais_rts_search` which
provide the same results programmatically for AI coding agents:

```json
{
  "request": "refactor the auth layer",
  "intent_type": "modify_existing_feature",
  "confidence": 0.85,
  "scope": {
    "primary_files": [
      {"file_id": "...", "reason": "Features: feat_auth", "confidence": 0.8}
    ]
  }
}
```

## Search vs. Scope

| Feature | `ais-rts search` | `ais-rts scope` |
|---------|-----------------|-----------------|
| Output | Compact text | Full JSON packet |
| Verbose mode | Always | `--verbose` flag |
| Format options | None | `--format json/text/markdown` |
| Use case | Quick lookup | Detailed scope resolution |

## Dashboard Search

The Scope Explorer page (`/scope`) on the dashboard provides a visual interface
for semantic search. Enter a query, click "Resolve", and see results with
intent type, confidence, and primary files with features and responsibilities.

## Debug Panel

The dashboard debug panel at the bottom of the home page lets you test queries
against the graph and see the raw JSON response in a terminal-style display.
Useful for debugging scope resolution before relying on it for code changes.

## Best Practices

1. **Be specific** — "add user login endpoint for POST /auth/login" is more
   effective than "add endpoint"
2. **Use file paths** when you know the target area: "refactor the validation
   layer in src/validation/contract_validator.py"
3. **Start with search, then scope** — Use `search` for quick discovery, then
   `scope --verbose` for detailed resolution before planning code changes

## Limitations

- Semantic search requires the Kùzu graph to be built (`ais-rts project`)
- Intent classification is regex-based, not ML-based — it may misclassify
  ambiguous queries
- Symbol name search uses CONTAINS matching, not semantic similarity
- Results are limited to entities tracked in the canonical JSON contracts