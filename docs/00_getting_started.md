# AIS-RTS — Getting Started

This guide walks you through installing AIS-RTS, scanning your first project, setting up the MCP server for AI agents, and working with multiple projects.

## 1. Installation

**Prerequisites:** Python 3.10+, Git, pip. For the dashboard: Node.js 18+.

### Option A: Clone + editable install (recommended)

**Linux / macOS:**
```bash
git clone https://github.com/4waymedia/ais-rts.git
cd ais-rts
python -m venv venv
source venv/bin/activate
pip install -e ".[all]"
```

**Windows (PowerShell):**
```powershell
git clone https://github.com/4waymedia/ais-rts.git
cd ais-rts
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -e ".[all]"
```

> **Note:** If you downloaded a ZIP from GitHub instead of cloning, make sure you're
> inside the extracted folder (not a parent). The directory should contain
> `pyproject.toml`, `setup.py`, and a `src/` folder. If not, look one level deeper.
> For the best experience, use `git clone` — it's required for the pre-commit hook,
> webhook server, incremental extraction, and test projects features.

### Option B: Direct pip install (no clone)

```bash
pip install "ais-rts[all] @ git+https://github.com/4waymedia/ais-rts.git"
```

### Option C: Core only (zero external dependencies)

```bash
pip install git+https://github.com/4waymedia/ais-rts.git
# Core install gives you: analyze, scope, project, status, search
# For graph support: pip install kuzu
# For MCP server:    pip install mcp httpx
```

### Verify

```bash
ais-rts --help
```

## 2. Quick Demo — Scan AIS-RTS Itself

The cloned AIS-RTS repo is itself a Python project. Scan it to see the system in action:

```bash
cd ais-rts

# Extract project structure (48 files, 299 symbols, 12 endpoints, 97 entities)
ais-rts analyze

# Build the Kùzu graph database
ais-rts project

# View results
ais-rts status

# Ask a scope question
ais-rts scope "refactor the scope engine" --verbose --format text

# Start the dashboard
ais-rts dashboard
# Open http://localhost:3000
# Demo login: 15555555555 / 123456
```

## 3. Scan Your Own Project

AIS-RTS scans the current working directory. No special project setup required.

### Quick one-time scan

```bash
cd /path/to/your/project
ais-rts analyze              # Extracts everything
ais-rts project              # Builds the graph
ais-rts status               # See what was found
```

Data is stored in `./data/` by default. Add `data/` to `.gitignore`.

### Persistent setup (recommended)

```bash
cd /path/to/your/project
ais-rts init                 # Creates .ais-rts/ directory with config
ais-rts analyze --data-root .ais-rts/data
ais-rts project --data-root .ais-rts/data
```

The `.ais-rts/` directory stores all extracted data, graph, and logs. It's automatically added to `.gitignore`.

### Daily workflow

```bash
# After making code changes, re-scan only what changed
ais-rts analyze --incremental

# Before editing, understand scope
ais-rts scope "change the login flow" --verbose --format text

# Quick search
ais-rts search "auth endpoints"
```

## 4. Set Up the MCP Server (For AI Agents)

The MCP server lets AI coding agents (Cline, Continue, etc.) query your project's structure through 9 tools.

### Start the server

```bash
ais-rts mcp-server
# Or directly:
python -m src.mcp.ais_rts_server
```

The server runs on stdio and is designed to be launched by your AI agent's MCP configuration.

### Configure your AI agent

Add this to your MCP config (e.g., `~/.continue/config.yaml` for Cline):

```yaml
mcpServers:
  ais-rts:
    command: python
    args:
      - "-m"
      - "src.mcp.ais_rts_server"
    cwd: /path/to/your/project
    env:
      PYTHONPATH: /path/to/ais-rts/src
```

The MCP server exposes these tools:

| Tool | Purpose |
|------|---------|
| `resolve_scope` | Convert NL query into verified code scope |
| `require_files` | Return files agent must read before editing |
| `validate_plan` | Check proposed edits against resolved scope |
| `validate_edit_scope` | Pre-apply edit boundary check |
| `lookup_symbol` | Find functions, classes, configs, entities |
| `explain_file` | Compact semantic file summary |
| `impact_analysis` | Identify downstream impacts of changes |
| `boot_context` | Load project manifest and protocol rules |
| `protocol_status` | Verify workflow completeness |

Full API reference: [`docs/22_api_reference.md`](22_api_reference.md)

## 5. Working with Multiple Projects

### Register projects

```bash
ais-rts projects register --root /path/to/project-a --name "API Server"
ais-rts projects register --root /path/to/project-b --name "Frontend"
ais-rts projects list
```

### Scan across projects

```bash
# Scan a specific project
cd /path/to/project-a && ais-rts analyze

# Register and scan in one step
ais-rts analyze --data-root /path/to/project-a/.ais-rts/data
```

### Dashboard multi-project view

```bash
ais-rts dashboard
```

The dashboard shows all registered projects in a table with status, file counts, symbols, and last scan time. Use project selector tabs to switch between them.

### Global registry

All projects are stored in `~/.ais-rts/projects.json`. You can inspect it:

```bash
cat ~/.ais-rts/projects.json
```

## 6. Quick Evaluation — Test Projects

Test AIS-RTS against any public GitHub repo in one command:

```bash
# Clone + scan a small repo
ais-rts test-projects add pytest-dev/iniconfig

# Clone + scan a medium repo
ais-rts test-projects add fastapi/fastapi --name fastapi

# List all test projects
ais-rts test-projects list

# View in dashboard
ais-rts dashboard
```

Test projects are cloned into `tests/fixtures/` and appear in the multi-project dashboard table alongside your own projects. They're `.gitignore`'d — never committed to your repo.

Full guide: [`docs/24_test_projects_guide.md`](24_test_projects_guide.md)

## 7. Git Integration (Optional)

### Pre-commit hook

Validates contracts and checks impact on every commit:

```bash
ais-rts install-hook

# Strict mode — blocks commits on validation failure
export AIS_RTS_STRICT=1
```

### Webhook server

Auto-trigger re-extraction on git push (for CI/CD):

```bash
export AIS_RTS_WEBHOOK_SECRET="your-secret-here"
ais-rts webhook --port 8099
```

## 8. Monitoring + Alerts

```bash
# One-shot health check
ais-rts alerts

# Send test alert to verify Slack/Discord webhook
export AIS_RTS_ALERT_WEBHOOK_URL="https://hooks.slack.com/services/..."
ais-rts alerts --test

# Health check HTTP endpoint
python -m src.cli.deploy health --port 8080
# GET http://localhost:8080/health
```

## 9. Next Steps

| I want to... | Read |
|-------------|------|
| See all CLI commands | [`docs/17_cli_guide.md`](17_cli_guide.md) |
| Understand the dashboard | [`docs/19_dashboard_guide.md`](19_dashboard_guide.md) |
| Use semantic search | [`docs/20_semantic_search_guide.md`](20_semantic_search_guide.md) |
| Deploy to production | [`docs/23_deployment_guide.md`](23_deployment_guide.md) |
| Troubleshoot issues | [`docs/21_troubleshooting.md`](21_troubleshooting.md) |
| Full API reference | [`docs/22_api_reference.md`](22_api_reference.md) |

## Project Structure

```
your-project/
├── .ais-rts/              # AIS-RTS data (gitignored)
│   ├── data/
│   │   ├── extracted/     # JSON contracts (files, symbols, imports, etc.)
│   │   ├── graph/         # Kùzu database
│   │   ├── semantic/      # Semantic labels
│   │   └── tracking/      # Pipeline metrics
│   └── project_config.json
├── src/                   # Your source code
├── tests/                 # Your tests
└── ...