# ****************************************************************************************
# File: graph_registry.py
# Location: src/graph/
# Description: Canonical registry for all Kùzu graph node types and relationship types.
#              This is the SINGLE SOURCE OF TRUTH shared between kuzu_projection.py and
#              the TypeScript API route. Any new node or relationship type MUST be
#              registered here first.
#
# Usage:
#   from src.graph.graph_registry import NODE_TYPES, RELATIONSHIP_TYPES, DEFAULT_DB_PATH
#
#   # Export JSON for TypeScript:
#   python -c "from src.graph.graph_registry import export_json; print(export_json())"
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import json
from typing import Dict, FrozenSet, List

# ── Node Types ───────────────────────────────────────────────────────────────
# Every Kùzu node table. Order matters: nodes are created in this order during
# schema initialization.

NODE_TYPES: List[str] = [
    "Project",
    "Folder",
    "File",
    "Symbol",
    "Import",
    "ConfigKey",
    "DataEntity",
    "Endpoint",
    "Responsibility",
    "Feature",
    "FileSemantics",
    "SymbolSemantics",
    "ExternalDependency",
    "ConfigUsage",
    "DataEntityUsage",
]

# ── Relationship Types (Stored Factual Edges) ────────────────────────────────
# Every Kùzu relationship table that represents a FACTUAL, stored edge.
# These are the only edges that get projected into the graph database.
# Order matters: relationships are created in this order during schema init.

RELATIONSHIP_TYPES: List[str] = [
    "CONTAINS",              # Folder → File (parent folder contains this file)
    "FOLDER_CONTAINS",       # Folder → Folder (nested folder hierarchy)
    "BELONGS_TO",            # File → Folder (file belongs to parent folder)
    "DEFINES",               # File → Symbol (file defines this symbol)
    "IMPORTS",               # File → Import (file imports this module)
    "USES_CONFIG",           # File → ConfigKey (file reads a config key)
    "USES_ENTITY",           # File → DataEntity (file uses a data entity)
    "BINDS_TO",              # File → Endpoint (file binds to an HTTP endpoint)
    "HAS_RESPONSIBILITY",    # File → Responsibility (file has this responsibility)
    "BELONGS_TO_FEATURE",    # File → Feature (file belongs to this feature)
    "HAS_SEMANTICS",         # File → FileSemantics (file has these semantics)
    "SYMBOL_HAS_SEMANTICS",  # Symbol → SymbolSemantics (symbol has these semantics)
    "DEPENDS_ON_PKG",        # Import → ExternalDependency (import resolves to external pkg)
    "DEPENDS_ON_FILE",       # File → File (file depends on another file)
    "CALLS",                 # File → File (file A calls a function defined in file B)
]

# ═══════════════════════════════════════════════════════════════════════════════
# LIKELY_IMPACTS is intentionally NOT a stored factual edge.
#
# It is a QUERY-TIME TRAVERSAL RESULT, not a projected graph table.
# Storing millions of weak inferred edges bloats the graph and destroys
# query performance. Impact analysis should be computed at query time using
# bounded traversal over factual edges + semantic search.
#
# When graph-mode is "full", LIKELY_IMPACTS is still created, but it is
# never part of standard/default projection.
# ═══════════════════════════════════════════════════════════════════════════════

# Relationship types that are NOT node tables (used by route.ts for filtering)
RELATIONSHIP_TABLE_SET: FrozenSet[str] = frozenset(RELATIONSHIP_TYPES)

# Future actual-usage edge types (Sprint 3 — NOT YET PROJECTED)
# These will be added incrementally after graph contract is stable:
# NOTE: CALLS is now an active stored edge (moved to RELATIONSHIP_TYPES in Sprint 3)
FUTURE_USAGE_EDGES: List[str] = [
    "INSTANTIATES",    # Function → Class (function instantiates this class)
    "EXTENDS",         # Class → Class (class extends another class)
    "IMPLEMENTS",      # Class → Interface (class implements this interface)
    "READS_CONFIG",    # Symbol → ConfigKey (function reads this config)
    "WRITES_CONFIG",   # Symbol → ConfigKey (function writes this config)
    "QUERIES_ENTITY",  # Symbol → DataEntity (function queries this entity)
    "MUTATES_ENTITY",  # Symbol → DataEntity (function mutates this entity)
]

# Node-to-label mapping for the frontend (type → property used as display label)
NODE_LABEL_MAP: Dict[str, str] = {
    "File": "name",
    "Symbol": "name",
    "Import": "id",
    "ConfigKey": "id",
    "DataEntity": "id",
    "Endpoint": "id",
    "Responsibility": "id",
    "Feature": "id",
    "FileSemantics": "id",
    "SymbolSemantics": "id",
    "ExternalDependency": "id",
    "Project": "id",
    "Folder": "id",
    "ConfigUsage": "id",
    "DataEntityUsage": "id",
    "Info": "id",
}

# Edge-to-label mapping for the frontend (Kùzu rel type → displayed label)
EDGE_LABEL_MAP: Dict[str, str] = {
    "CONTAINS": "contains",
    "FOLDER_CONTAINS": "contains",
    "BELONGS_TO": "belongs to",
    "DEFINES": "defines",
    "IMPORTS": "imports",
    "USES_CONFIG": "uses config",
    "USES_ENTITY": "uses entity",
    "BINDS_TO": "binds to",
    "HAS_RESPONSIBILITY": "has responsibility",
    "BELONGS_TO_FEATURE": "belongs to feature",
    "HAS_SEMANTICS": "has semantics",
    "SYMBOL_HAS_SEMANTICS": "symbol semantics",
    "DEPENDS_ON_PKG": "depends on pkg",
    "DEPENDS_ON_FILE": "depends on file",
    "LIKELY_IMPACTS": "likely impacts",
    "CALLS": "calls",
}

# ── DB Path Resolution ───────────────────────────────────────────────────────
# Default Kùzu database path relative to project root.
DEFAULT_DB_DIR = ".ais-rts/data/graph"
DEFAULT_DB_NAME = "graph.kuzudb"
DEFAULT_DB_PATH = f"{DEFAULT_DB_DIR}/{DEFAULT_DB_NAME}"


def export_json() -> str:
    """Export registry as JSON for TypeScript consumption."""
    return json.dumps(
        {
            "nodeTypes": NODE_TYPES,
            "relationshipTypes": RELATIONSHIP_TYPES,
            "relationshipTableSet": list(RELATIONSHIP_TABLE_SET),
            "futureUsageEdges": FUTURE_USAGE_EDGES,
            "nodeLabelMap": NODE_LABEL_MAP,
            "edgeLabelMap": EDGE_LABEL_MAP,
            "defaultDbPath": DEFAULT_DB_PATH,
            "defaultDbDir": DEFAULT_DB_DIR,
            "defaultDbName": DEFAULT_DB_NAME,
        },
        indent=2,
    )