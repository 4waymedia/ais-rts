# AIS-RTS Test Projects Guide

Use `ais-rts test-projects` to clone any public GitHub repo as an auto-configured AIS-RTS test fixture. One command clones, scans, builds the graph, and registers it in the multi-project dashboard.

## Quick Start

```bash
# Clone + scan a small repo
ais-rts test-projects add pytest-dev/iniconfig

# Clone by owner/repo shorthand
ais-rts test-projects add fastapi/fastapi --name fastapi

# Clone + scan a full URL
ais-rts test-projects add https://github.com/tiangolo/fastapi.git --depth 1

# Just clone, skip scanning (scan later with update)
ais-rts test-projects add encode/httpx --skip-scan

# List all test projects
ais-rts test-projects list

# Update a project (git pull + re-scan)
ais-rts test-projects update fastapi

# Update all test projects at once
ais-rts test-projects update-all

# Remove a project (deletes clone + unregisters)
ais-rts test-projects remove iniconfig
```

## How It Works

1. **Clone** — shallow-clones the repo into `tests/fixtures/<name>/` (depth=1 by default)
2. **Scan** — runs the full AIS-RTS extraction pipeline on the cloned code
3. **Graph** — builds the Kùzu graph database for scope resolution
4. **Register** — adds to `~/.ais-rts/projects.json` with GitHub metadata

Test projects appear automatically in the multi-project dashboard table.

## What You Can Do

| Goal | Command |
|------|---------|
| Test AIS-RTS against real code | `add owner/repo` |
| Compare scan quality | Scan different repos and compare symbol/entity counts |
| Debug extraction | Clone a buggy repo, scan with `--verbose` |
| CI smoke test | `add my-org/core-lib && ais-rts status` |
| Demo | Clone a well-known project, open dashboard, show Graph Viewer |

## Command Reference

### `ais-rts test-projects add <url>`

| Flag | Default | Purpose |
|------|---------|---------|
| `--name`, `-n` | repo name | Display name in dashboard |
| `--branch`, `-b` | default branch | Branch to clone |
| `--depth`, `-d` | 1 | Shallow clone depth |
| `--skip-scan` | false | Clone only, don't scan |
| `--skip-pull` | false | Don't pull if already cloned |

### URL formats accepted

```
pytest-dev/iniconfig                            # owner/repo shorthand
https://github.com/tiangolo/fastapi              # HTTPS URL
https://github.com/tiangolo/fastapi.git          # HTTPS URL with .git
git@github.com:tiangolo/fastapi.git              # SSH URL
```

## Dashboard Integration

After adding a test project, the dashboard shows it alongside other registered projects. Test projects are identified by `source_type: "github"` in the registry and display their source repo URL and commit SHA.

```bash
ais-rts dashboard
# Visit http://localhost:3000 → see "fastapi" in the project table
# Click on it → view stats: files, symbols, endpoints, entities
# Go to /graph → interactive Kùzu graph visualization
```

## Where Files Live

```
tests/fixtures/
  ├── iniconfig/           # Cloned from pytest-dev/iniconfig
  │   ├── src/             # (repo source)
  │   └── data/            # AIS-RTS extracted data
  │       ├── extracted/   # JSON contracts
  │       └── graph/       # Kùzu database
  └── fastapi/             # Cloned from tiangolo/fastapi
      └── data/            # ...
```

The `tests/fixtures/` directory is `.gitignore`'d — cloned repos are never committed to your AIS-RTS repo.

## Tips

- **Small repos first**: Start with repos under 100 Python files to get quick feedback. Use `--depth 1` for speed.
- **Warning for large repos**: Repos with >500 Python files warn you before scanning — the extraction may take minutes.
- **Private repos**: Must have SSH keys configured (`git@github.com:...` URLs). HTTPS URLs with credentials also work.
- **Non-Python repos**: AIS-RTS will still clone them and run file discovery, but symbol/import extraction will be minimal.
- **Rescanning**: After `git pull` in the cloned repo, run `test-projects update <name>` to refresh extraction.
- **Commit SHA tracked**: The registry stores the HEAD commit SHA — useful for reproducibility.