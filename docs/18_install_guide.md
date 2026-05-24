# AIS-RTS Installation Guide

## Requirements

- Python 3.10+
- pip (updated: `pip install --upgrade pip`)
- Git (optional, for hooks)
- Node.js 18+ (optional, for dashboard)

## Install Methods

### Editable Install (development)
```bash
git clone https://github.com/4waymedia/ais-rts.git
cd ais-rts
python -m venv venv
source venv/bin/activate  # Windows: .\venv\Scripts\Activate.ps1
pip install -e ".[all]"
```

### Core Only (stdlib — zero deps)
```bash
pip install -e .
```

### With Optional Components
```bash
pip install -e ".[graph]"     # Kùzu graph database
pip install -e ".[mcp]"       # MCP server interface
pip install -e ".[qdrant]"    # Qdrant vector search
pip install -e ".[hooks]"     # Pre-commit hooks
pip install -e ".[dev]"       # Development + testing
```

### From GitHub (not yet published)
```bash
pip install git+https://github.com/4waymedia/ais-rts.git
```

## Verify Installation
```bash
ais-rts --help
```

## Frontend Dashboard
```bash
cd frontend
npm install
npm run dev    # http://localhost:3000
```
Or from CLI:
```bash
ais-rts dashboard