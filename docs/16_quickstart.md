# AIS-RTS Quickstart

Get AIS-RTS running on your project in under 5 minutes.

## Prerequisites

- Python 3.10+
- Git (for pre-commit hooks)
- Node.js 18+ (for dashboard, optional)

## Installation

```bash
# Clone and install
git clone https://github.com/4waymedia/ais-rts.git
cd ais-rts
python -m venv venv
source venv/bin/activate  # or .\venv\Scripts\Activate.ps1 on Windows
pip install -e ".[all]"
```

## First Scan

```bash
# Run the full extraction pipeline
ais-rts analyze

# Build the Kùzu graph database
ais-rts project

# Check results
ais-rts status
```

Expected output: 48 files, 299 symbols, 12 endpoints, 97 data entities (for AIS-RTS self-scan).

## Resolve Scope

```bash
# Ask AIS-RTS where to make a change
ais-rts scope "refactor the auth layer" --verbose --format text

# Search the graph
ais-rts search "add user login endpoint"
```

## Start the Dashboard

```bash
ais-rts dashboard
# Open http://localhost:3000
# Login: 15555555555 / 123456 (Admin demo)
```

## Incremental Extraction

After your first scan, subsequent changes only require re-extracting changed files:

```bash
# Show what changed since last scan
python src/extractors/incremental_extractor.py --status

# Run incremental extraction
ais-rts analyze --incremental
```

## Graph Viewer

Explore your codebase as a color-coded relationship graph:

```bash
ais-rts dashboard
# Visit /graph in the sidebar — click nodes, pan, zoom
```

## Webhook Server (CI/CD)

Auto-trigger extraction on git push:

```bash
# Start the webhook server
export AIS_RTS_WEBHOOK_SECRET="your-secret-here"
ais-rts webhook

# Or trigger manually
ais-rts webhook --trigger
```

## Install Git Hooks (optional)

```bash
ais-rts install-hook
# Now every commit validates contracts and checks impact
```

## Scan Your Own Project

```bash
cd /path/to/your/project
ais-rts init
ais-rts analyze --data-root .ais-rts/extracted
ais-rts project
ais-rts dashboard
```

## Next Steps

- Read the [CLI Guide](docs/17_cli_guide.md) for all commands
- Read the [Installation Guide](docs/18_install_guide.md) for advanced setup
- Read the [Dashboard Guide](docs/19_dashboard_guide.md) for frontend features