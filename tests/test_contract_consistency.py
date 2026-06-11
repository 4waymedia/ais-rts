"""Verify Python/TypeScript contract consistency (Phase 26 Sprint 2.4).

Ensures graph_registry.py NODE_TYPES and RELATIONSHIP_TYPES match the
TypeScript constants in route.ts, and that DB paths are consistent.
"""

import json
import re
import sys
from pathlib import Path

# Import Python registry
sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "graph"))
from graph_registry import (
    NODE_TYPES,
    RELATIONSHIP_TYPES,
    DEFAULT_DB_PATH,
)

# Paths
ROOT = Path(__file__).parent.parent
TS_ROUTE = ROOT / "frontend" / "src" / "app" / "api" / "ais-rts" / "graph" / "route.ts"
TS_TRAVERSE = ROOT / "frontend" / "src" / "app" / "api" / "ais-rts" / "traverse" / "route.ts"
TS_HEALTH = ROOT / "frontend" / "src" / "app" / "api" / "ais-rts" / "graph" / "health" / "route.ts"


def _extract_ts_array(source: str, var_name: str) -> list:
    """Extract a TS const array like: const FOO = ['a', 'b'];"""
    # Find the variable declaration and extract its array content
    pattern = rf'const\s+{var_name}\s*=\s*\[([^\]]*)\]'
    match = re.search(pattern, source, re.DOTALL)
    if not match:
        return []
    # Parse the array content
    content = match.group(1)
    # Extract string literals
    items = re.findall(r'"([^"]*)"', content)
    if not items:
        items = re.findall(r"'([^']*)'", content)
    return items


class TestRouteTs:
    """Verify route.ts mirrors Python graph_registry.py."""

    @classmethod
    def setup_class(cls):
        cls.source = TS_ROUTE.read_text(encoding="utf-8")

    def test_node_types_match(self):
        ts_nodes = _extract_ts_array(self.source, "NODE_TYPES")
        assert set(ts_nodes) == set(NODE_TYPES), (
            f"Mismatch!\nPython: {sorted(NODE_TYPES)}\nTypeScript: {sorted(ts_nodes)}"
        )

    def test_relationship_types_match(self):
        ts_rels = _extract_ts_array(self.source, "RELATIONSHIP_TYPES")
        assert set(ts_rels) == set(RELATIONSHIP_TYPES), (
            f"Mismatch!\nPython: {sorted(RELATIONSHIP_TYPES)}\nTypeScript: {sorted(ts_rels)}"
        )

    def test_db_path_matches(self):
        """DB_PATH in route.ts matches Python DEFAULT_DB_PATH."""
        # Check for DB_PATH = "..."
        match = re.search(r'const\s+DB_PATH\s*=\s*"([^"]*)"', self.source)
        assert match, "DB_PATH not found in route.ts"
        ts_db = match.group(1)
        assert ts_db == DEFAULT_DB_PATH, (
            f"DB path mismatch! Python: {DEFAULT_DB_PATH}, TS: {ts_db}"
        )


class TestTraverseRouteTs:
    """Verify traverse/route.ts uses same DB_PATH."""

    @classmethod
    def setup_class(cls):
        cls.source = TS_TRAVERSE.read_text(encoding="utf-8")

    def test_db_path_matches(self):
        match = re.search(r'const\s+DB_PATH\s*=\s*"([^"]*)"', self.source)
        assert match, "DB_PATH not found in traverse/route.ts"
        assert match.group(1) == DEFAULT_DB_PATH


class TestHealthRouteTs:
    """Verify health/route.ts uses same DB_PATH."""

    @classmethod
    def setup_class(cls):
        cls.source = TS_HEALTH.read_text(encoding="utf-8")

    def test_db_path_matches(self):
        match = re.search(r'const\s+DB_PATH\s*=\s*"([^"]*)"', self.source)
        assert match, "DB_PATH not found in health/route.ts"
        assert match.group(1) == DEFAULT_DB_PATH


class TestAllDbPathsConsistent:
    """All three TS files + Python agree on DB path."""

    def test_db_path_uniform(self):
        paths = set()
        for path in [TS_ROUTE, TS_TRAVERSE, TS_HEALTH]:
            source = path.read_text(encoding="utf-8")
            match = re.search(r'const\s+DB_PATH\s*=\s*"([^"]*)"', source)
            assert match, f"DB_PATH not found in {path.name}"
            paths.add(match.group(1))
        paths.add(DEFAULT_DB_PATH)
        assert len(paths) == 1, f"Multiple DB paths found: {paths}"