# AIS-RTS CLI Guide

## Commands

| Command | Purpose |
|---------|---------|
| `ais-rts analyze` | Run full extraction pipeline |
| `ais-rts scope "query"` | Resolve scope from natural language |
| `ais-rts init` | Progressive initialization |
| `ais-rts project` | Build/rebuild Kùzu graph |
| `ais-rts status` | Project health dashboard |
| `ais-rts clean` | Tiered artifact cleanup |
| `ais-rts dashboard` | Start Next.js dashboard |
| `ais-rts search "query"` | Semantic graph search |
| `ais-rts projects` | List/register projects |
| `ais-rts analyze --incremental` | Run incremental extraction (changed files only) |
| `ais-rts webhook` | Start git webhook server (port 8099) |
| `ais-rts webhook --trigger` | Trigger pipeline via webhook |
| `ais-rts webhook --trigger --full` | Trigger full (non-incremental) pipeline |
| `ais-rts uninstall` | Remove AIS-RTS from a project |
| `ais-rts install-hook` | Install pre-commit hook |
| `ais-rts uninstall-hook` | Remove pre-commit hook |

## Common Workflows

### Scan a project
```bash
ais-rts analyze
ais-rts project
ais-rts status
```

### Resolve scope before editing
```bash
ais-rts scope "refactor the auth layer" --verbose --format text
```

### Search the graph
```bash
ais-rts search "add user login endpoint"
ais-rts scope "change config loading" --format markdown
```

### Clean up
```bash
ais-rts clean --tier 1 --yes      # Remove caches
ais-rts clean --tier 2 --dry-run  # Preview generated artifacts
ais-rts clean --tier 3 --dry-run  # Preview graph rebuild
```

### Dashboard
```bash
ais-rts dashboard              # Start on port 3000
ais-rts dashboard --port 8080  # Custom port
```

### Incremental extraction
```bash
# Run only on changed files (requires previous full scan)
ais-rts analyze --incremental

# Check what changed since last scan
python src/extractors/incremental_extractor.py --status

# Force full re-scan next time
python src/extractors/incremental_extractor.py --clear

# Update snapshot after manual scan
python src/extractors/incremental_extractor.py --update
```

### Webhook server
```bash
# Start the webhook server (default: 127.0.0.1:8099)
ais-rts webhook

# Bind to specific interface
ais-rts webhook --port 9090 --bind 0.0.0.0

# Trigger pipeline synchronously (one-shot)
ais-rts webhook --trigger

# Trigger full non-incremental pipeline
ais-rts webhook --trigger --full
```

The webhook server supports GitHub, GitLab, and Bitbucket webhooks. Set `AIS_RTS_WEBHOOK_SECRET` to enable HMAC/token verification. The dashboard also has an interactive **Graph Viewer** (`ais-rts dashboard` → Graph Viewer in sidebar) powered by Cytoscape.js, with color-coded nodes and real-time polling.

## Environment Variables

| Variable | Purpose |
|----------|---------|
| `AIS_RTS_STRICT=1` | Block commits on validation failure (pre-commit hook) |
| `AIS_RTS_WEBHOOK_SECRET` | HMAC/token secret for webhook verification |
