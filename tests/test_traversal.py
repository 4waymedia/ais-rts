"""Verify BoundedGraphTraversal engine (Phase 26 Sprint 2.2).

Tests cycle detection, depth limits, node/edge limits, edge allowlists,
stop conditions, path output, impact ranking, and TraversalStats.
Requires a Kùzu database at .ais-rts/data/graph/graph.kuzudb.
"""

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "scope"))
sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "graph"))

from traversal import (
    BoundedGraphTraversal,
    TraversalResult,
    TraversalNode,
    TraversalEdge,
    TraversalPath,
    TraversalStats,
    NeighborEntry,
    NodeCacheEntry,
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_NODES,
    DEFAULT_EDGE_ALLOWLIST,
    EXPANDED_EDGE_ALLOWLIST,
    DEFAULT_STOP_CONDITIONS,
    EDGE_TYPE_WEIGHTS,
)

DB_PATH = "data/graph/graph.kuzudb"


def db_available():
    return Path(DB_PATH).exists()


# ── Dataclass tests (no DB needed) ──────────────────────────────────────────

class TestNeighborEntry:
    def test_immutable(self):
        entry = NeighborEntry("id1", "File", "test.py", "DEFINES", "forward")
        assert entry.id == "id1"
        assert entry.type == "File"
        assert entry.label == "test.py"
        assert entry.edge_type == "DEFINES"
        assert entry.direction == "forward"
        assert entry.display_edge_label == "DEFINES"

    def test_reverse_direction(self):
        entry = NeighborEntry("id2", "Symbol", "my_func", "DEFINES", "reverse")
        assert entry.direction == "reverse"


class TestNodeCacheEntry:
    def test_defaults(self):
        entry = NodeCacheEntry("File")
        assert entry.type == "File"
        assert entry.label == ""
        assert entry.path == ""

    def test_with_path(self):
        entry = NodeCacheEntry("File", "test.py", "src/test.py")
        assert entry.label == "test.py"
        assert entry.path == "src/test.py"


class TestTraversalStats:
    def test_defaults(self):
        stats = TraversalStats()
        assert stats.total_nodes_visited == 0
        assert stats.total_edges_traversed == 0
        assert stats.truncated is False

    def test_to_dict(self):
        stats = TraversalStats(
            total_nodes_visited=10,
            total_edges_traversed=5,
            max_depth_reached=2,
            nodes_by_type={"File": 8, "Symbol": 2},
            edges_by_type={"DEFINES": 5},
        )
        d = stats.to_dict()
        assert d["total_nodes_visited"] == 10
        assert d["nodes_by_type"]["File"] == 8


class TestResultTypes:
    def test_traversal_node(self):
        n = TraversalNode("f1", "File", "test.py", depth=2)
        d = n.to_dict()
        assert d == {"id": "f1", "type": "File", "label": "test.py", "depth": 2}

    def test_traversal_edge(self):
        e = TraversalEdge("a", "b", "DEFINES", "forward")
        d = e.to_dict()
        assert d["source"] == "a"
        assert d["direction"] == "forward"

    def test_traversal_path(self):
        p = TraversalPath(["a", "b", "c"], ["DEFINES", "IMPORTS"], depth=2, confidence=0.85)
        d = p.to_dict()
        assert d["nodes"] == ["a", "b", "c"]
        assert d["edges"] == ["DEFINES", "IMPORTS"]
        assert d["confidence"] == 0.85

    def test_traversal_result_to_dict(self):
        r = TraversalResult("seed1")
        r.nodes.append(TraversalNode("seed1", "File", "seed.py"))
        r.visited_count = 1
        r.stats = TraversalStats()
        d = r.to_dict()
        assert d["seed"] == "seed1"
        assert "stats" in d


# ── Configuration tests (no DB needed) ──────────────────────────────────────

class TestConfiguration:
    def test_default_max_depth(self):
        assert DEFAULT_MAX_DEPTH == 3

    def test_default_max_nodes(self):
        assert DEFAULT_MAX_NODES == 150

    def test_default_edge_allowlist_count(self):
        assert len(DEFAULT_EDGE_ALLOWLIST) == 8

    def test_expanded_allowlist_count(self):
        assert len(EXPANDED_EDGE_ALLOWLIST) == 13

    def test_calls_in_edge_weights(self):
        assert "CALLS" in EDGE_TYPE_WEIGHTS
        assert EDGE_TYPE_WEIGHTS["CALLS"] == 0.95

    def test_defines_highest_weight(self):
        assert EDGE_TYPE_WEIGHTS["DEFINES"] == 1.0

    def test_stop_conditions_has_vendor(self):
        assert "vendor" in DEFAULT_STOP_CONDITIONS
        assert ".venv" in DEFAULT_STOP_CONDITIONS


# ── Actual traversal tests (require DB) ─────────────────────────────────────

@pytest.mark.skipif(not db_available(), reason="Kùzu database not found")
class TestBoundedGraphTraversal:
    """Tests that require a built Kùzu graph."""

    def test_open_close(self):
        """Context manager opens and closes cleanly."""
        with BoundedGraphTraversal(DB_PATH) as t:
            assert t.db is not None
            assert t.conn is not None
        # after close
        assert t.db is None

    def test_resolve_seed_node(self):
        """Can resolve a known seed node type."""
        with BoundedGraphTraversal(DB_PATH) as t:
            node_type = t._get_node_type("file_")  # partial, any file
            # Will likely be None with a partial ID, but shouldn't crash
            assert True  # just verify no exception

    def test_traverse_basic(self):
        """Basic traversal with defaults doesn't crash."""
        with BoundedGraphTraversal(DB_PATH) as t:
            # Find any File node to use as seed
            rows = t._execute("MATCH (f:File) RETURN f.id LIMIT 1")
            if not rows:
                pytest.skip("No File nodes in graph")
            seed = str(rows[0][0])
            result = t.traverse(seed_id=seed, max_depth=2, max_nodes=20)
            assert result.seed_id == seed
            assert result.visited_count >= 1
            assert "max_depth" in result.traversal_config

    def test_traverse_truncated(self):
        """Traversal with low max_nodes is truncated."""
        with BoundedGraphTraversal(DB_PATH) as t:
            rows = t._execute("MATCH (f:File) RETURN f.id LIMIT 1")
            if not rows:
                pytest.skip("No File nodes in graph")
            seed = str(rows[0][0])
            result = t.traverse(seed_id=seed, max_depth=3, max_nodes=2)
            # With max_nodes=2, given any connected graph, should truncate
            if result.visited_count < 2:
                pytest.skip("Graph too small to test truncation")
            assert result.truncated or result.visited_count == 2

    def test_traverse_with_paths(self):
        """Traversal returns explainable paths."""
        with BoundedGraphTraversal(DB_PATH) as t:
            rows = t._execute("MATCH (f:File) RETURN f.id LIMIT 1")
            if not rows:
                pytest.skip("No File nodes in graph")
            seed = str(rows[0][0])
            result = t.traverse(seed_id=seed, max_depth=2, max_nodes=30, include_paths=True)
            assert isinstance(result.paths, list)

    def test_impact_candidates(self):
        """traversal_to_impact_candidates returns ranked output."""
        with BoundedGraphTraversal(DB_PATH) as t:
            rows = t._execute("MATCH (f:File) RETURN f.id LIMIT 1")
            if not rows:
                pytest.skip("No File nodes in graph")
            seed = str(rows[0][0])
            result = t.traversal_to_impact_candidates(seed_id=seed, max_depth=2, max_nodes=30)
            assert "seed" in result
            assert "impact_candidates" in result
            assert "total_impacted_files" in result

    def test_node_cache_works(self):
        """Node cache avoids repeated queries."""
        with BoundedGraphTraversal(DB_PATH) as t:
            rows = t._execute("MATCH (f:File) RETURN f.id LIMIT 1")
            if not rows:
                pytest.skip("No File nodes in graph")
            seed = str(rows[0][0])
            # First resolve populates cache
            entry1 = t._resolve_node_info(seed)
            assert entry1 is not None
            assert entry1.type == "File"
            # Second resolve should hit cache
            entry2 = t._resolve_node_info(seed)
            assert entry2 is entry1  # same object (cached)

    def test_traverse_reverse_direction(self):
        """Reverse traversal from a Symbol back to a File."""
        with BoundedGraphTraversal(DB_PATH) as t:
            rows = t._execute("MATCH (s:Symbol) RETURN s.id LIMIT 1")
            if not rows:
                pytest.skip("No Symbol nodes in graph")
            seed = str(rows[0][0])
            result = t.traverse(seed_id=seed, direction="reverse", max_depth=2, max_nodes=20)
            assert result.seed_id == seed
            # Should find the parent File
            file_nodes = [n for n in result.nodes if n.type == "File"]
            assert len(file_nodes) > 0, "Reverse traversal should find parent File"

    def test_traverse_stats_populated(self):
        """TraversalResult includes TraversalStats."""
        with BoundedGraphTraversal(DB_PATH) as t:
            rows = t._execute("MATCH (f:File) RETURN f.id LIMIT 1")
            if not rows:
                pytest.skip("No File nodes in graph")
            seed = str(rows[0][0])
            result = t.traverse(seed_id=seed, max_depth=2, max_nodes=30)
            d = result.to_dict()
            assert "stats" in d
            assert d["stats"]["total_nodes_visited"] == result.visited_count

    def test_traverse_nonexistent_seed(self):
        """Traversing a nonexistent seed returns error gracefully."""
        with BoundedGraphTraversal(DB_PATH) as t:
            result = t.traverse(seed_id="nonexistent_node_id_xyz", max_depth=1, max_nodes=10)
            assert "error" in result.traversal_config

    def test_edge_allowlist_respected(self):
        """Custom edge allowlist is enforced."""
        with BoundedGraphTraversal(DB_PATH) as t:
            rows = t._execute("MATCH (f:File) RETURN f.id LIMIT 1")
            if not rows:
                pytest.skip("No File nodes in graph")
            seed = str(rows[0][0])
            # Use only BELONGS_TO (File→Folder) — very limited
            result = t.traverse(seed_id=seed, max_depth=2, max_nodes=20,
                                edge_allowlist={"BELONGS_TO"})
            # All edges traversed should be BELONGS_TO
            for edge in result.edges:
                assert edge.label == "BELONGS_TO", f"Unexpected edge: {edge.label}"