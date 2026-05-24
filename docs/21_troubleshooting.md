# AIS-RTS Troubleshooting Guide

## Common Issues and Solutions

### "No module named 'src'"

**Cause**: Python can't find the AIS-RTS source packages.

**Solution**:
```bash
pip install -e .    # Installs in editable mode with entry points
ais-rts --help      # Verify the CLI works
```

Or set `PYTHONPATH` manually:
```bash
export PYTHONPATH=.
python scripts/run_all_extractors.py
```

### "Kùzu graph not found"

**Cause**: The graph database hasn't been built yet. This error appears when
running `ais-rts scope`, `ais-rts search`, or `ais-rts status` before building.

**Solution**:
```bash
ais-rts analyze    # Run extraction pipeline first
ais-rts project    # Build Kùzu graph
ais-rts status     # Verify: "Graph Database: ✅ available"
```

### "Extraction pipeline failed on fixture project"

**Cause**: PYTHONPATH not set when running end-to-end tests from the fixture directory.

**Solution**: The test already handles this:
```python
env = os.environ.copy()
env["PYTHONPATH"] = str(PROJECT_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
```

Run tests from the project root:
```bash
python tests/test_end_to_end.py
```

### "Expected X Python files, got Y"

**Cause**: The fixture project has more or fewer files than expected. This can
happen if new test scripts or temporary files are added to the fixture directory.

**Solution**: Check the fixture directory for unexpected files:
```bash
ls tests/fixtures/sample_project_basic/**/*.py
```

Update the expected count in `tests/fixtures/expected/sample_project_basic_expected.json`.

### "npm: command not found" when running `ais-rts dashboard`

**Cause**: Node.js / npm is not installed or not on PATH.

**Solution**: Install Node.js 18+ from https://nodejs.org, then:
```bash
cd frontend
npm install
npm run dev
```

Or skip the dashboard and use the CLI tools instead.

### "ModuleNotFoundError: No module named 'kuzu'"

**Cause**: Kùzu is not installed. It's an optional dependency.

**Solution**:
```bash
pip install -e ".[graph]"    # Install Kùzu
# or
pip install -e ".[all]"      # Install everything
```

### "Invalid API Response: The provider returned an empty response"

**Cause**: The local LLM server (llama.cpp) crashed or timed out mid-generation.
Not an AIS-RTS issue — this happens at the protocol layer.

**Solution**:
1. Restart the llama.cpp server
2. Reduce session context (avoid verbose output from extraction pipeline)
3. Set lower temperature (0.2–0.3) in your Cline/Continue config

### "Subprocess error: No such file or directory" in extractors

**Cause**: The pip-installed entry point doesn't correspond to a real script path.
This mainly affects legacy extractors that hardcode `data/extracted/` paths.

**Solution**:
Run from the project root directory:
```bash
cd /path/to/ais-rts
ais-rts analyze
```

### "Database is locked" (Kùzu)

**Cause**: Another process has the Kùzu database open. Only one connection is
supported per database file.

**Solution**:
1. Close any other terminals running `ais-rts scope` or `ais-rts search`
2. Delete and rebuild: `ais-rts clean --tier 3 --yes && ais-rts project`

### "pip install -e ." fails with argparse error

**Cause**: The old `setup.py` used argparse for its installer logic, which
conflicted with pip's egg_info command.

**Solution**: This was fixed in Phase 21A. The new `setup.cfg` and `pyproject.toml`
use declarative setuptools config. If you encounter this, update to latest:
```bash
git pull
pip install -e .
```

### Frontend shows "Failed to resolve scope"

**Cause**: The MCP server is not running or the API proxy is misconfigured.

**Solution**:
1. Start the MCP server: `python src/mcp/ais_rts_server.py`
2. Verify the proxy in `frontend/next.config.js`: `/api/ais-rts/:path*` → `localhost:8000`
3. Check the dashboard is running: `ais-rts dashboard`

### "Kùzu graph query failed" in pre-commit hook

**Cause**: The pre-commit hook tried to run impact analysis but the Kùzu graph
is stale or missing.

**Solution**:
```bash
ais-rts analyze    # Re-run extraction
ais-rts project    # Rebuild graph
```
Or set `AIS_RTS_STRICT=0` (default) so the hook warns but doesn't block commits.

## Diagnostic Commands

```bash
ais-rts status          # Project health dashboard
ais-rts clean --tier 1  # Check for cache bloat
ais-rts doctor          # Validate environment (coming soon)
python tests/test_end_to_end.py  # Run regression tests
```

## Getting Help

- Check `docs/` for all guides
- Run `ais-rts --help` for CLI reference
- Check `PROGRESS.md` for build status
- File issues at https://github.com/4waymedia/ais-rts/issues