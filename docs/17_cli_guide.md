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

## Environment Variables

| Variable | Purpose |
|----------|---------|
| `AIS_RTS_STRICT=1` | Block commits on validation failure (pre-commit hook) |