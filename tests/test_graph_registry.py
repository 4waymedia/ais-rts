"""Verify graph_registry.py constants (Phase 26 Sprint 2.1)."""

import json
import sys
from pathlib import Path

# Allow importing from src/graph
sys.path.insert(0, str(Path(__file__).parent.parent / "src" / "graph"))

from graph_registry import (
    NODE_TYPES,
    RELATIONSHIP_TYPES,
    RELATIONSHIP_TABLE_SET,
    FUTURE_USAGE_EDGES,
    NODE_LABEL_MAP,
    EDGE_LABEL_MAP,
    DEFAULT_DB_PATH,
    DEFAULT_DB_DIR,
    DEFAULT_DB_NAME,
    export_json,
)


class TestNodeTypes:
    def test_count(self):
        assert len(NODE_TYPES) == 15, f"Expected 15 node types, got {len(NODE_TYPES)}"

    def test_includes_file(self):
        assert "File" in NODE_TYPES

    def test_includes_symbol(self):
        assert "Symbol" in NODE_TYPES


class TestRelationshipTypes:
    def test_count(self):
        assert len(RELATIONSHIP_TYPES) == 15, f"Expected 15, got {len(RELATIONSHIP_TYPES)}"

    def test_includes_calls(self):
        assert "CALLS" in RELATIONSHIP_TYPES, "CALLS must be in active relationship types (Sprint 3)"

    def test_excludes_likely_impacts(self):
        assert "LIKELY_IMPACTS" not in RELATIONSHIP_TYPES, "LIKELY_IMPACTS must NOT be a stored relationship"

    def test_relationship_table_set_matches(self):
        assert RELATIONSHIP_TABLE_SET == frozenset(RELATIONSHIP_TYPES)


class TestFutureEdges:
    def test_calls_not_in_future(self):
        assert "CALLS" not in FUTURE_USAGE_EDGES, "CALLS was moved to active, should not be in FUTURE"

    def test_instantiates_still_future(self):
        assert "INSTANTIATES" in FUTURE_USAGE_EDGES


class TestLabelMaps:
    def test_calls_in_edge_label_map(self):
        assert "CALLS" in EDGE_LABEL_MAP
        assert EDGE_LABEL_MAP["CALLS"] == "calls"

    def test_all_relationship_types_have_labels(self):
        for rel in RELATIONSHIP_TYPES:
            assert rel in EDGE_LABEL_MAP, f"Missing EDGE_LABEL_MAP entry for {rel}"

    def test_all_node_types_have_labels(self):
        for node in NODE_TYPES:
            assert node in NODE_LABEL_MAP, f"Missing NODE_LABEL_MAP entry for {node}"


class TestDBPath:
    def test_default_db_path_format(self):
        assert DEFAULT_DB_PATH == f"{DEFAULT_DB_DIR}/{DEFAULT_DB_NAME}"

    def test_db_name(self):
        assert DEFAULT_DB_NAME == "graph.kuzudb"

    def test_db_dir(self):
        assert DEFAULT_DB_DIR == ".ais-rts/data/graph"


class TestExportJson:
    def test_export_is_valid_json(self):
        result = export_json()
        data = json.loads(result)
        assert isinstance(data, dict)

    def test_export_contains_node_types(self):
        data = json.loads(export_json())
        assert data["nodeTypes"] == NODE_TYPES

    def test_export_contains_relationship_types(self):
        data = json.loads(export_json())
        assert data["relationshipTypes"] == RELATIONSHIP_TYPES

    def test_export_contains_db_path(self):
        data = json.loads(export_json())
        assert data["defaultDbPath"] == DEFAULT_DB_PATH