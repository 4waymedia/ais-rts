# ****************************************************************************************
# File: traversal.py
# Location: src/scope/
# Description: Bounded graph traversal engine for query-time impact analysis.
#              Replaces massive stored LIKELY_IMPACTS with computed, explainable
#              traversal results over factual edges. Uses BFS with hard controls
#              to prevent recursion loops and edge explosions.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import json
import sys
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple, Union

import kuzu

sys.path.insert(0, str(Path(__file__).parent.parent / "graph"))

from graph_registry import RELATIONSHIP_TYPES, NODE_TYPES

# ── Default Traversal Configuration ─────────────────────────────────────────

DEFAULT_MAX_DEPTH = 3
DEFAULT_MAX_NODES = 150
DEFAULT_MAX_EDGES = 500

# Edge type weights for impact ranking (higher = stronger signal)
EDGE_TYPE_WEIGHTS: Dict[str, float] = {
    "DEFINES": 1.0,
    "IMPORTS": 0.9,
    "BINDS_TO": 0.85,
    "USES_CONFIG": 0.8,
    "USES_ENTITY": 0.8,
    "DEPENDS_ON_FILE": 0.75,
    "HAS_RESPONSIBILITY": 0.7,
    "BELONGS_TO_FEATURE": 0.7,
    "DEPENDS_ON_PKG": 0.5,
    "CONTAINS": 0.4,
    "BELONGS_TO": 0.4,
    "HAS_SEMANTICS": 0.4,
    "SYMBOL_HAS_SEMANTICS": 0.4,
    "CALLS": 0.95,
}

# Forward-only edges (from→to relationship):
# File DEFINES Symbol     — a file defines a symbol
# File IMPORTS Import      — a file imports a module
# File USES_CONFIG ConfigKey
# File USES_ENTITY DataEntity
# File BINDS_TO Endpoint
# Folder CONTAINS File/Folder
# File BELONGS_TO Folder
# File HAS_RESPONSIBILITY Responsibility
# File BELONGS_TO_FEATURE Feature
# File HAS_SEMANTICS FileSemantics
# Symbol SYMBOL_HAS_SEMANTICS SymbolSemantics
# Import DEPENDS_ON_PKG ExternalDependency

# The reverse direction is implicitly supported by traversing "backwards"
# across these same edges (e.g., Symbol → File via DEFINES in reverse).

DEFAULT_EDGE_ALLOWLIST: FrozenSet[str] = frozenset([
    "DEFINES",
    "IMPORTS",
    "USES_CONFIG",
    "USES_ENTITY",
    "BINDS_TO",
    "DEPENDS_ON_FILE",
    "HAS_RESPONSIBILITY",
    "BELONGS_TO_FEATURE",
])

# Expanded allowlist for broader traversal (used in "full" mode)
EXPANDED_EDGE_ALLOWLIST: FrozenSet[str] = frozenset([
    "DEFINES",
    "IMPORTS",
    "USES_CONFIG",
    "USES_ENTITY",
    "BINDS_TO",
    "DEPENDS_ON_FILE",
    "DEPENDS_ON_PKG",
    "HAS_RESPONSIBILITY",
    "BELONGS_TO_FEATURE",
    "HAS_SEMANTICS",
    "SYMBOL_HAS_SEMANTICS",
    "BELONGS_TO",
    "CONTAINS",
])

# Stop conditions — node IDs or type+path patterns that halt traversal
DEFAULT_STOP_CONDITIONS: FrozenSet[str] = frozenset([
    "external_dependency",
    "vendor",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "site-packages",
    "dist-packages",
    ".git",
    "migrations",
    "test_fixture",
])

# ── Neighbor Entry Type ──────────────────────────────────────────────────────

@dataclass(frozen=True)
class NeighborEntry:
    """An immutable entry for a graph neighbor discovered during traversal."""
    id: str
    type: str
    label: str
    edge_type: str
    direction: str  # "forward" or "reverse"

    @property
    def display_edge_label(self) -> str:
        return self.edge_type


# ── Node Cache ──────────────────────────────────────────────────────────────

@dataclass
class NodeCacheEntry:
    """Cached node info to avoid repeated Kùzu queries."""
    type: str
    label: str = ""
    path: str = ""  # file path (File nodes only)


# ── Traversal Stats ─────────────────────────────────────────────────────────

@dataclass
class TraversalStats:
    """Summary statistics for a traversal."""
    total_nodes_visited: int = 0
    total_edges_traversed: int = 0
    total_paths_recorded: int = 0
    truncated: bool = False
    max_depth_reached: int = 0
    nodes_by_type: Dict[str, int] = field(default_factory=dict)
    edges_by_type: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_nodes_visited": self.total_nodes_visited,
            "total_edges_traversed": self.total_edges_traversed,
            "total_paths_recorded": self.total_paths_recorded,
            "truncated": self.truncated,
            "max_depth_reached": self.max_depth_reached,
            "nodes_by_type": dict(self.nodes_by_type),
            "edges_by_type": dict(self.edges_by_type),
        }


# ── Result Types ────────────────────────────────────────────────────────────

class TraversalNode:
    """A node encountered during traversal."""
    __slots__ = ("id", "type", "label", "depth")
    
    def __init__(self, node_id: str, node_type: str, label: str = "", depth: int = 0):
        self.id = node_id
        self.type = node_type
        self.label = label
        self.depth = depth

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "type": self.type, "label": self.label, "depth": self.depth}


class TraversalEdge:
    """An edge traversed between two nodes."""
    __slots__ = ("source", "target", "label", "direction")

    def __init__(self, source: str, target: str, label: str, direction: str = "forward"):
        self.source = source
        self.target = target
        self.label = label
        self.direction = direction  # "forward" or "reverse"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "source": self.source,
            "target": self.target,
            "label": self.label,
            "direction": self.direction,
        }


class TraversalPath:
    """An explainable path from a seed node to a reached node."""
    __slots__ = ("nodes", "edges", "depth", "confidence")

    def __init__(
        self,
        nodes: List[str],
        edges: List[str],
        depth: int = 0,
        confidence: float = 0.5,
    ):
        self.nodes = nodes
        self.edges = edges
        self.depth = depth
        self.confidence = confidence

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodes": self.nodes,
            "edges": self.edges,
            "depth": self.depth,
            "confidence": round(self.confidence, 2),
        }


class TraversalResult:
    """Complete result of a bounded graph traversal."""
    __slots__ = (
        "seed_id",
        "nodes",
        "edges",
        "paths",
        "truncated",
        "visited_count",
        "max_depth_reached",
        "traversal_config",
        "stats",
    )

    def __init__(self, seed_id: str):
        self.seed_id = seed_id
        self.nodes: List[TraversalNode] = []
        self.edges: List[TraversalEdge] = []
        self.paths: List[TraversalPath] = []
        self.truncated = False
        self.visited_count = 0
        self.max_depth_reached = 0
        self.traversal_config: Dict[str, Any] = {}
        self.stats = TraversalStats()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "seed": self.seed_id,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
            "paths": [p.to_dict() for p in self.paths],
            "truncated": self.truncated,
            "visited_count": self.visited_count,
            "max_depth_reached": self.max_depth_reached,
            "stats": self.stats.to_dict(),
            "traversal_config": self.traversal_config,
        }


# ── Bounded Graph Traversal Engine ──────────────────────────────────────────

class BoundedGraphTraversal:
    """Performs bounded BFS traversal over the Kùzu factual edge graph.

    Replaces the old stored LIKELY_IMPACTS approach with query-time,
    explainable impact analysis. Hard controls prevent recursion loops
    and edge explosions.
    """

    def __init__(self, db_path: str):
        """Initialize with a path to the Kùzu database."""
        self.db_path = Path(db_path)
        self.db: Optional[kuzu.Database] = None
        self.conn: Optional[kuzu.Connection] = None
        self._node_cache: Dict[str, NodeCacheEntry] = {}

    def open(self) -> None:
        """Open the Kùzu database connection."""
        self.db = kuzu.Database(str(self.db_path))
        self.conn = kuzu.Connection(self.db)

    def close(self) -> None:
        """Close the Kùzu database connection."""
        if self.conn:
            self.conn = None
        if self.db:
            self.db = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False

    def _execute(self, query: str) -> List[List[Any]]:
        """Execute a Cypher query and return rows."""
        if not self.conn:
            raise RuntimeError("Database connection not open. Call open() first.")
        result = self.conn.execute(query)
        rows = []
        while result.has_next():
            rows.append(result.get_next())
        return rows

    @staticmethod
    def _escape(value: str) -> str:
        """Escape a string value for Cypher."""
        return value.replace("'", "''").replace("\\", "\\\\")

    def _resolve_node_info(self, node_id: str) -> Optional[NodeCacheEntry]:
        """Resolve node type, label, and path. Results are cached.

        Probes each node table individually since Kùzu v0.11 does not
        reliably support UNION ALL across different node tables.
        """
        if node_id in self._node_cache:
            return self._node_cache[node_id]

        nid_escaped = self._escape(node_id)

        # Probe each node type individually (stop at first match)
        node_type = None
        for nt in NODE_TYPES:
            try:
                rows = self._execute(
                    f"MATCH (n:{nt} {{id: '{nid_escaped}'}}) RETURN n.id LIMIT 1"
                )
                if rows and rows[0]:
                    node_type = nt
                    break
            except Exception:
                continue

        if node_type is None:
            return None

        label = node_id
        path = ""

        # Fetch display label
        try:
            if node_type == "File":
                label_rows = self._execute(
                    f"MATCH (n:File {{id: '{nid_escaped}'}}) RETURN n.name, n.path LIMIT 1"
                )
                if label_rows:
                    label = str(label_rows[0][0]) if label_rows[0][0] else node_id
                    path = str(label_rows[0][1]) if len(label_rows) > 1 and label_rows[0][1] else ""
            elif node_type == "Symbol":
                label_rows = self._execute(
                    f"MATCH (n:Symbol {{id: '{nid_escaped}'}}) RETURN n.name LIMIT 1"
                )
                if label_rows and label_rows[0][0]:
                    label = str(label_rows[0][0])
        except Exception:
            pass

        entry = NodeCacheEntry(type=node_type, label=label, path=path)
        self._node_cache[node_id] = entry
        return entry

    def _get_node_type(self, node_id: str) -> Optional[str]:
        """Determine the type of a node (uses cache)."""
        entry = self._resolve_node_info(node_id)
        return entry.type if entry else None

    def _get_node_label(self, node_id: str, node_type: str) -> str:
        """Get a human-readable label for a node (uses cache)."""
        entry = self._node_cache.get(node_id)
        if entry and entry.label:
            return entry.label
        return node_id

    def _get_node_path(self, node_id: str) -> str:
        """Get file path for a node (uses cache, File nodes only)."""
        entry = self._node_cache.get(node_id)
        if entry:
            return entry.path
        return ""

    def _should_stop(self, node_id: str, node_type: Optional[str], stop_conditions: Set[str]) -> bool:
        """Check if traversal should stop at this node."""
        # Check by node ID patterns
        node_lower = node_id.lower()
        for condition in stop_conditions:
            if condition in node_lower:
                return True

        # Check by node type
        if node_type == "ExternalDependency":
            return True
        if node_type in ("FileSemantics", "SymbolSemantics"):
            return True

        # Check File path patterns
        if node_type == "File":
            rows = self._execute(
                f"MATCH (n:File {{id: '{self._escape(node_id)}'}}) RETURN n.path LIMIT 1"
            )
            if rows and rows[0][0]:
                path_lower = str(rows[0][0]).lower()
                for condition in stop_conditions:
                    if condition in path_lower:
                        return True

        return False

    def traverse(
        self,
        seed_id: str,
        direction: str = "both",
        max_depth: int = DEFAULT_MAX_DEPTH,
        max_nodes: int = DEFAULT_MAX_NODES,
        edge_allowlist: Optional[Union[FrozenSet[str], List[str]]] = None,
        stop_conditions: Optional[Union[FrozenSet[str], List[str]]] = None,
        include_paths: bool = True,
    ) -> TraversalResult:
        """Perform bounded BFS traversal from a seed node.

        Args:
            seed_id: The starting node ID (file_id, symbol_id, etc.)
            direction: "forward", "reverse", or "both" (default)
            max_depth: Maximum traversal depth (default: 3)
            max_nodes: Maximum total nodes to visit (default: 150)
            edge_allowlist: Set of allowed edge types (default: DEFAULT_EDGE_ALLOWLIST)
            stop_conditions: Set of stop condition substrings (default: DEFAULT_STOP_CONDITIONS)
            include_paths: Whether to record explainable paths (default: True)

        Returns:
            TraversalResult with nodes, edges, paths, and metadata
        """
        if edge_allowlist is None:
            edge_allowlist = DEFAULT_EDGE_ALLOWLIST
        if isinstance(edge_allowlist, list):
            edge_allowlist = frozenset(edge_allowlist)

        if stop_conditions is None:
            stop_conditions = DEFAULT_STOP_CONDITIONS
        if isinstance(stop_conditions, list):
            stop_conditions = frozenset(stop_conditions)
        stop_set: Set[str] = set(stop_conditions)

        result = TraversalResult(seed_id)
        result.traversal_config = {
            "max_depth": max_depth,
            "max_nodes": max_nodes,
            "direction": direction,
            "edge_allowlist": sorted(edge_allowlist),
            "stop_conditions": sorted(stop_set),
        }

        # Resolve the seed node type and label
        seed_type = self._get_node_type(seed_id)
        if seed_type is None:
            result.traversal_config["error"] = f"Seed node not found: {seed_id}"
            return result

        seed_label = self._get_node_label(seed_id, seed_type)
        seed_node = TraversalNode(seed_id, seed_type, seed_label, depth=0)
        result.nodes.append(seed_node)

        # BFS state
        visited: Set[str] = {seed_id}
        queue: deque = deque()
        # Each queue entry: (node_id, node_type, depth, path_nodes, path_edges)
        queue.append((seed_id, seed_type, 0, [seed_id], []))
        result.visited_count = 1
        node_depth: Dict[str, int] = {seed_id: 0}

        while queue:
            current_id, current_type, depth, path_nodes, path_edges = queue.popleft()

            # Depth limit
            if depth >= max_depth:
                continue

            # Node count limit
            if result.visited_count >= max_nodes:
                result.truncated = True
                break

            next_depth = depth + 1
            neighbor_batches: List[Tuple[str, str, str, str]] = []

            # Query outgoing edges (forward direction)
            if direction in ("forward", "both"):
                for edge_type in edge_allowlist:
                    try:
                        rows = self._execute(
                            f"MATCH (a {{id: '{self._escape(current_id)}'}})"
                            f"-[r:{edge_type}]->(b) "
                            f"RETURN b.id LIMIT 50"
                        )
                        for row in rows:
                            neighbor_id = str(row[0])
                            info = self._resolve_node_info(neighbor_id)
                            neighbor_type = info.type if info else "Unknown"
                            neighbor_label = info.label if info else neighbor_id
                            neighbor_batches.append((neighbor_id, neighbor_type, neighbor_label, edge_type))
                    except Exception:
                        pass

            # Query incoming edges (reverse direction)
            if direction in ("reverse", "both"):
                for edge_type in edge_allowlist:
                    try:
                        rows = self._execute(
                            f"MATCH (a)-[r:{edge_type}]->(b {{id: '{self._escape(current_id)}'}}) "
                            f"RETURN a.id LIMIT 50"
                        )
                        for row in rows:
                            neighbor_id = str(row[0])
                            info = self._resolve_node_info(neighbor_id)
                            neighbor_type = info.type if info else "Unknown"
                            neighbor_label = info.label if info else neighbor_id
                            neighbor_batches.append(
                                (neighbor_id, neighbor_type, neighbor_label, f"REV_{edge_type}")
                            )
                    except Exception:
                        pass

            for neighbor_id, neighbor_type, neighbor_label, edge_key in neighbor_batches:
                # Check for duplicates
                if neighbor_id in visited:
                    continue

                # Check stop conditions
                if self._should_stop(neighbor_id, neighbor_type, stop_set):
                    continue

                # Node count limit (checked per-neighbor to be more precise)
                if result.visited_count >= max_nodes:
                    result.truncated = True
                    break

                # Determine edge direction label
                edge_dir = "reverse" if edge_key.startswith("REV_") else "forward"
                edge_label = edge_key[4:] if edge_key.startswith("REV_") else edge_key

                visited.add(neighbor_id)
                result.visited_count += 1
                node_depth[neighbor_id] = next_depth
                result.max_depth_reached = max(result.max_depth_reached, next_depth)

                node = TraversalNode(
                    neighbor_id, neighbor_type, neighbor_label, depth=next_depth
                )
                result.nodes.append(node)

                edge = TraversalEdge(
                    current_id if edge_dir == "forward" else neighbor_id,
                    neighbor_id if edge_dir == "forward" else current_id,
                    edge_label,
                    direction=edge_dir,
                )
                result.edges.append(edge)

                # Build explainable path
                new_path_nodes = path_nodes + [neighbor_id]
                new_path_edges = path_edges + [edge_label]
                if include_paths:
                    confidence = 1.0 if edge_dir == "forward" else 0.85
                    # Reduce confidence with depth
                    confidence = max(0.3, confidence - (next_depth * 0.1))
                    path = TraversalPath(
                        nodes=new_path_nodes,
                        edges=new_path_edges,
                        depth=next_depth,
                        confidence=confidence,
                    )
                    result.paths.append(path)

                # Enqueue for further traversal
                queue.append(
                    (neighbor_id, neighbor_type, next_depth, new_path_nodes, new_path_edges)
                )

            if result.truncated:
                break

        # Sync stats into the TraversalStats object
        result.stats.total_nodes_visited = result.visited_count
        result.stats.total_edges_traversed = len(result.edges)
        result.stats.total_paths_recorded = len(result.paths)
        result.stats.truncated = result.truncated
        result.stats.max_depth_reached = result.max_depth_reached
        for n in result.nodes:
            result.stats.nodes_by_type[n.type] = result.stats.nodes_by_type.get(n.type, 0) + 1
        for e in result.edges:
            result.stats.edges_by_type[e.label] = result.stats.edges_by_type.get(e.label, 0) + 1

        return result

    @staticmethod
    def _get_type_label_for_query(alias: str) -> str:
        """Build a coalesce expression for getting a label.
        
        Tries name first (File, Symbol), falls back to id.
        """
        return (
            f"COALESCE("
            f"{alias}.name, "
            f"{alias}.id"
            f")"
        )

    def traversal_to_impact_candidates(
        self,
        seed_id: str,
        max_depth: int = DEFAULT_MAX_DEPTH,
        max_nodes: int = DEFAULT_MAX_NODES,
    ) -> Dict[str, Any]:
        """High-level wrapper: traverse and return ranked impact candidates.
        
        This is the replacement for the old LIKELY_IMPACTS table lookup.
        Instead of querying millions of precomputed edges, we compute
        a bounded traversal and return ranked, explainable results.
        
        Args:
            seed_id: Starting node (file_id or symbol_id)
            max_depth: Maximum traversal depth
            max_nodes: Maximum nodes to visit
            
        Returns:
            Dict with ranked impact candidates, paths, and summary
        """
        result = self.traverse(
            seed_id=seed_id,
            direction="both",
            max_depth=max_depth,
            max_nodes=max_nodes,
            include_paths=True,
        )

        # Rank impact candidates by:
        # 1. Files are highest priority (directly impacted code)
        # 2. Depth 1 (directly connected) > depth 2 > depth 3
        # 3. Forward edges (higher confidence) > reverse edges
        
        file_nodes = [n for n in result.nodes if n.type == "File" and n.id != seed_id]
        ranked = sorted(
            file_nodes,
            key=lambda n: (n.depth, -len([p for p in result.paths if p.nodes[-1] == n.id])),
        )

        return {
            "seed": seed_id,
            "impact_candidates": [
                {
                    "file_id": n.id,
                    "label": n.label,
                    "depth": n.depth,
                    "paths_to": [
                        p.to_dict()
                        for p in result.paths
                        if p.nodes[-1] == n.id
                    ][:3],
                }
                for n in ranked[:20]
            ],
            "total_impacted_files": len(file_nodes),
            "truncated": result.truncated,
            "max_depth_reached": result.max_depth_reached,
            "traversal_config": result.traversal_config,
        }


# ── CLI ──────────────────────────────────────────────────────────────────────

def main():
    """CLI for testing the bounded traversal engine."""
    import argparse

    parser = argparse.ArgumentParser(
        description="Bounded Graph Traversal — query-time impact analysis"
    )
    parser.add_argument("--seed", "-s", type=str, required=True, help="Seed node ID")
    parser.add_argument(
        "--db-path",
        type=str,
        default=".ais-rts/data/graph/graph.kuzudb",
        help="Path to Kùzu database",
    )
    parser.add_argument(
        "--max-depth",
        type=int,
        default=DEFAULT_MAX_DEPTH,
        help=f"Maximum traversal depth (default: {DEFAULT_MAX_DEPTH})",
    )
    parser.add_argument(
        "--max-nodes",
        type=int,
        default=DEFAULT_MAX_NODES,
        help=f"Maximum nodes to visit (default: {DEFAULT_MAX_NODES})",
    )
    parser.add_argument(
        "--direction",
        choices=["forward", "reverse", "both"],
        default="both",
        help="Traversal direction (default: both)",
    )
    parser.add_argument(
        "--expanded",
        action="store_true",
        help="Use expanded edge allowlist (more edge types)",
    )
    parser.add_argument(
        "--impact",
        action="store_true",
        help="Return ranked impact candidates (LIKELY_IMPACTS replacement)",
    )
    parser.add_argument(
        "--output", "-o", type=str, default=None, help="Output JSON file"
    )

    args = parser.parse_args()

    edge_allowlist = EXPANDED_EDGE_ALLOWLIST if args.expanded else None

    with BoundedGraphTraversal(args.db_path) as traversal:
        if args.impact:
            result = traversal.traversal_to_impact_candidates(
                seed_id=args.seed,
                max_depth=args.max_depth,
                max_nodes=args.max_nodes,
            )
        else:
            result = traversal.traverse(
                seed_id=args.seed,
                direction=args.direction,
                max_depth=args.max_depth,
                max_nodes=args.max_nodes,
                edge_allowlist=edge_allowlist,
                include_paths=True,
            )
            result = result.to_dict()

        output = json.dumps(result, indent=2)
        if args.output:
            Path(args.output).parent.mkdir(parents=True, exist_ok=True)
            with open(args.output, "w", encoding="utf-8") as f:
                f.write(output)
            print(f"Traversal result written to: {args.output}")
        else:
            print(output)


if __name__ == "__main__":
    main()