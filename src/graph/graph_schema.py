# ****************************************************************************************
# File: graph_schema.py
# Location: src/graph/
# Description: Schema registry for Kùzu graph projection. Defines canonical field
#              mappings, required fields, and relationship schemas.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

from typing import Any, Dict, Optional

# ── Node Schema Registry ────────────────────────────────────────────────────
# Each node type defines:
#   - primary_key: canonical field name for the unique ID
#   - kuzu_id: field name in Kùzu (always "id")
#   - required: list of required canonical fields
#   - properties: Kùzu column definitions {kuzu_field: KUZU_TYPE}
#   - field_map: maps canonical_field -> kuzu_field


NODE_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "Project": {
        "primary_key": "project_id",
        "required": ["project_id"],
        "properties": {"id": "STRING"},
        "field_map": {"project_id": "id"},
    },
    "Folder": {
        "primary_key": "folder_id",
        "required": ["folder_id"],
        "properties": {"id": "STRING"},
        "field_map": {"folder_id": "id"},
    },
    "File": {
        "primary_key": "file_id",
        "required": ["file_id", "path"],
        "properties": {
            "id": "STRING",
            "path": "STRING",
            "name": "STRING",
            "extension": "STRING",
            "line_count": "INT64",
            "hash": "STRING",
        },
        "field_map": {
            "file_id": "id",
            "path": "path",
            "name": "name",
            "extension": "extension",
            "line_count": "line_count",
            "hash": "hash",
        },
    },
    "Symbol": {
        "primary_key": "symbol_id",
        "required": ["symbol_id", "name"],
        "properties": {
            "id": "STRING",
            "name": "STRING",
            "qualified_name": "STRING",
            "symbol_type": "STRING",
        },
        "field_map": {
            "symbol_id": "id",
            "name": "name",
            "qualified_name": "qualified_name",
            "symbol_type": "symbol_type",
        },
    },
    "Import": {
        "primary_key": "import_id",
        "required": ["import_id"],
        "properties": {"id": "STRING"},
        "field_map": {"import_id": "id"},
    },
    "ConfigKey": {
        "primary_key": "config_key",  # config_keys.json is a list of strings
        "required": ["config_key"],
        "properties": {"id": "STRING"},
        "field_map": {"config_key": "id"},
        "is_string_list": True,  # Also accepts plain strings
    },
    "DataEntity": {
        "primary_key": "data_entity_id",
        "required": ["data_entity_id"],
        "properties": {"id": "STRING"},
        "field_map": {"data_entity_id": "id"},
    },
    "Endpoint": {
        "primary_key": "endpoint_id",
        "required": ["endpoint_id"],
        "properties": {"id": "STRING"},
        "field_map": {"endpoint_id": "id"},
    },
    "Responsibility": {
        "primary_key": "responsibility_id",
        "required": ["responsibility_id"],
        "properties": {"id": "STRING"},
        "field_map": {"responsibility_id": "id"},
    },
    "Feature": {
        "primary_key": "feature_id",
        "required": ["feature_id"],
        "properties": {"id": "STRING"},
        "field_map": {"feature_id": "id"},
    },
    "FileSemantics": {
        "primary_key": "file_semantic_id",
        "required": ["file_semantic_id"],
        "properties": {"id": "STRING"},
        "field_map": {"file_semantic_id": "id"},
    },
    "SymbolSemantics": {
        "primary_key": "symbol_semantic_id",
        "required": ["symbol_semantic_id"],
        "properties": {"id": "STRING"},
        "field_map": {"symbol_semantic_id": "id"},
    },
    "ExternalDependency": {
        "primary_key": "package_name",  # Derived from imports top_level_package
        "required": ["package_name"],
        "properties": {"id": "STRING"},
        "field_map": {"package_name": "id"},
    },
    "ConfigUsage": {
        "primary_key": "usage_id",
        "required": ["usage_id"],
        "properties": {"id": "STRING"},
        "field_map": {"usage_id": "id"},
    },
    "DataEntityUsage": {
        "primary_key": "entity_usage_id",
        "required": ["entity_usage_id"],
        "properties": {"id": "STRING"},
        "field_map": {"entity_usage_id": "id"},
    },
}

# ── Relationship Schema Registry ────────────────────────────────────────────
# Each relationship defines:
#   - from_node: source node type
#   - to_node: target node type
#   - from_key: canonical field for source ID in the relationship data
#   - to_key: canonical field for target ID in the relationship data
#   - properties: optional relationship properties {field: KUZU_TYPE}


REL_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "BELONGS_TO": {
        "from_node": "File",
        "to_node": "Folder",
        "from_key": "file_id",
        "to_key": "folder_id",
        "properties": {},
    },
    "CONTAINS": {
        "from_node": "Folder",
        "to_node": "File",
        "from_key": "folder_id",
        "to_key": "file_id",
        "properties": {},
    },
    "DEFINES": {
        "from_node": "File",
        "to_node": "Symbol",
        "from_key": "file_id",
        "to_key": "symbol_id",
        "properties": {},
    },
    "IMPORTS": {
        "from_node": "File",
        "to_node": "Import",
        "from_key": "file_id",
        "to_key": "import_id",
        "properties": {},
    },
    "DEPENDS_ON_PKG": {
        "from_node": "Import",
        "to_node": "ExternalDependency",
        "from_key": "import_id",
        "to_key": "package_name",  # from imports top_level_package
        "properties": {},
    },
    "USES_CONFIG": {
        "from_node": "File",
        "to_node": "ConfigKey",
        "from_key": "file_id",
        "to_key": "config_key",  # config_usages.json uses 'config_key'
        "properties": {"usage_type": "STRING", "line_number": "UINT32"},
    },
    "USES_ENTITY": {
        "from_node": "File",
        "to_node": "DataEntity",
        "from_key": "source_id",  # data_entity_usages.json uses 'source_id'
        "to_key": "data_entity_id",  # data_entity_usages.json uses 'data_entity_id'
        "properties": {"usage_type": "STRING", "line_number": "UINT32"},
    },
    "BINDS_TO": {
        "from_node": "File",
        "to_node": "Endpoint",
        "from_key": "target_id",
        "to_key": "endpoint_id",
        "properties": {"binding_type": "STRING"},
    },
    "HAS_RESPONSIBILITY": {
        "from_node": "File",
        "to_node": "Responsibility",
        "from_key": "file_id",
        "to_key": "responsibility_id",
        "properties": {},
    },
    "BELONGS_TO_FEATURE": {
        "from_node": "File",
        "to_node": "Feature",
        "from_key": "file_id",
        "to_key": "feature_id",
        "properties": {},
    },
    "HAS_SEMANTICS": {
        "from_node": "File",
        "to_node": "FileSemantics",
        "from_key": "file_id",
        "to_key": "file_semantic_id",
        "properties": {},
    },
    "SYMBOL_HAS_SEMANTICS": {
        "from_node": "Symbol",
        "to_node": "SymbolSemantics",
        "from_key": "symbol_id",
        "to_key": "symbol_semantic_id",
        "properties": {},
    },
    "LIKELY_IMPACTS": {
        "from_node": "File",
        "to_node": "File",
        "from_key": "source_id",
        "to_key": "target_id",
        "properties": {"strength": "FLOAT", "reason": "STRING", "relationship_id": "STRING"},
    },
    "DEPENDS_ON_FILE": {
        "from_node": "File",
        "to_node": "File",
        "from_key": "source_id",
        "to_key": "target_id",
        "properties": {"relationship_id": "STRING"},
    },
}


def get_node_schema(node_type: str) -> Optional[Dict[str, Any]]:
    """Get the schema for a node type."""
    return NODE_SCHEMAS.get(node_type)


def get_rel_schema(rel_type: str) -> Optional[Dict[str, Any]]:
    """Get the schema for a relationship type."""
    return REL_SCHEMAS.get(rel_type)


def project_node_for_kuzu(node_type: str, raw: Any) -> Optional[Dict[str, Any]]:
    """Project a raw record into Kùzu node fields.

    Returns dict of {kuzu_field: value} or None if invalid.
    """
    schema = NODE_SCHEMAS.get(node_type)
    if not schema:
        return None

    # Handle string lists (e.g., config_keys.json)
    if schema.get("is_string_list") and isinstance(raw, str):
        return {"id": raw}

    if not isinstance(raw, dict):
        return None

    # Check required fields
    missing = [f for f in schema["required"] if f not in raw or raw[f] in (None, "")]
    if missing:
        return None

    # Map fields
    projected = {}
    for source_field, kuzu_field in schema["field_map"].items():
        if source_field in raw:
            projected[kuzu_field] = raw[source_field]

    # Invariant: every projected node must have an id
    if "id" not in projected or projected["id"] in (None, ""):
        return None

    # Filter to only allowed properties
    allowed = set(schema["properties"].keys())
    return {key: value for key, value in projected.items() if key in allowed}


def get_id_field(node_type: str) -> str:
    """Get the canonical ID field name for a node type."""
    schema = NODE_SCHEMAS.get(node_type)
    return schema["primary_key"] if schema else "id"