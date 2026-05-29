# ****************************************************************************************
# File: kuzu_projection.py
# Location: src/graph/
# Description: Loads canonical JSON records into Kùzu graph database for traversal-
#              heavy queries. Kùzu is not the source of truth — it is a graph projection
#              of the canonical JSON records.
#
# Node Tables:
#   - Project
#   - Folder
#   - File
#   - Symbol
#   - Import
#   - ConfigKey
#   - DataEntity
#   - Endpoint
#   - Responsibility
#   - Feature
#   - FileSemantics
#   - SymbolSemantics
#   - ExternalDependency
#
# Relationship Tables (stored factual edges only):
#   - CONTAINS (Folder → File)
#   - FOLDER_CONTAINS (Folder → Folder)
#   - BELONGS_TO (File → Folder)
#   - DEFINES (File → Symbol)
#   - IMPORTS (File → Import)
#   - USES_CONFIG (File → ConfigKey)
#   - USES_ENTITY (File → DataEntity)
#   - BINDS_TO (File → Endpoint)
#   - HAS_RESPONSIBILITY (File → Responsibility)
#   - BELONGS_TO_FEATURE (File → Feature)
#   - HAS_SEMANTICS (File → FileSemantics)
#   - SYMBOL_HAS_SEMANTICS (Symbol → SymbolSemantics)
#   - DEPENDS_ON_PKG (Import → ExternalDependency)
#   - DEPENDS_ON_FILE (File → File, from resolved dependencies)
#
# NOTE: LIKELY_IMPACTS is NOT a stored edge. It is computed at query
# time via bounded traversal (see Sprint 2 in refactor plan).
#
# Usage:
#   python src/graph/kuzu_projection.py --data-root data
#   python src/graph/kuzu_projection.py --data-root data --db-path data/graph/ais_rts.kuzudb
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import argparse
import json
import shutil
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import kuzu

import sys
sys.path.insert(0, str(Path(__file__).parent))

from graph_registry import (
    NODE_TYPES,
    RELATIONSHIP_TYPES,
    DEFAULT_DB_PATH,
)
from graph_schema import (
    NODE_SCHEMAS,
    REL_SCHEMAS,
    get_id_field,
    get_node_schema,
    get_rel_schema,
    project_node_for_kuzu,
)


# ── Schema Definitions ──────────────────────────────────────────────────────

# Node table schemas: (table_name, columns)
# Note: Schemas are minimal - only id (PK) + essential fields for graph traversal
NODE_TABLES = [
    ("Project", "id STRING PRIMARY KEY"),
    ("Folder", "id STRING PRIMARY KEY"),
    ("File", "id STRING PRIMARY KEY, path STRING, name STRING, extension STRING, line_count INT64, hash STRING"),
    ("Symbol", "id STRING PRIMARY KEY, name STRING, qualified_name STRING, symbol_type STRING"),
    ("Import", "id STRING PRIMARY KEY"),
    ("ConfigKey", "id STRING PRIMARY KEY"),
    ("DataEntity", "id STRING PRIMARY KEY"),
    ("Endpoint", "id STRING PRIMARY KEY"),
    ("Responsibility", "id STRING PRIMARY KEY"),
    ("Feature", "id STRING PRIMARY KEY"),
    ("FileSemantics", "id STRING PRIMARY KEY"),
    ("SymbolSemantics", "id STRING PRIMARY KEY"),
    ("ExternalDependency", "id STRING PRIMARY KEY"),
    ("ConfigUsage", "id STRING PRIMARY KEY"),
    ("DataEntityUsage", "id STRING PRIMARY KEY"),
]

# Relationship table schemas: (table_name, src_table, dst_table, properties)
REL_TABLES = [
    (
        "CONTAINS",
        "Folder",
        "File",
        "",
    ),
    (
        "FOLDER_CONTAINS",
        "Folder",
        "Folder",
        "",
    ),
    (
        "BELONGS_TO",
        "File",
        "Folder",
        "",
    ),
    (
        "DEFINES",
        "File",
        "Symbol",
        "",
    ),
    (
        "IMPORTS",
        "File",
        "Import",
        "",
    ),
    (
        "USES_CONFIG",
        "File",
        "ConfigKey",
        "usage_type STRING, line_number UINT32",
    ),
    (
        "USES_ENTITY",
        "File",
        "DataEntity",
        "usage_type STRING, line_number UINT32",
    ),
    (
        "BINDS_TO",
        "File",
        "Endpoint",
        "binding_type STRING",
    ),
    (
        "HAS_RESPONSIBILITY",
        "File",
        "Responsibility",
        "",
    ),
    (
        "BELONGS_TO_FEATURE",
        "File",
        "Feature",
        "",
    ),
    (
        "HAS_SEMANTICS",
        "File",
        "FileSemantics",
        "",
    ),
    (
        "SYMBOL_HAS_SEMANTICS",
        "Symbol",
        "SymbolSemantics",
        "",
    ),
    (
        "DEPENDS_ON_PKG",
        "Import",
        "ExternalDependency",
        "",
    ),
    (
        "DEPENDS_ON_FILE",
        "File",
        "File",
        "relationship_id STRING",
    ),
    (
        "CALLS",
        "File",
        "File",
        "caller_qualified_name STRING, callee_expression STRING, callee_qualified_name STRING, start_line UINT32",
    ),
]


class KuzuProjection:
    """Manages Kùzu database projection of canonical JSON records."""

    def __init__(self, db_path: str, data_root: str):
        self.db_path = Path(db_path)
        self.data_root = Path(data_root)
        self.db: Optional[kuzu.Database] = None
        self.conn: Optional[kuzu.Connection] = None

    def open(self, recreate: bool = True) -> None:
        """Open (or recreate) the Kùzu database."""
        if recreate and self.db_path.exists():
            try:
                if self.db_path.is_dir():
                    shutil.rmtree(self.db_path)
                else:
                    self.db_path.unlink()
            except (OSError, PermissionError):
                # Locked by a previous run — clean up to a temp name
                stale = self.db_path.parent / f"{self.db_path.name}.stale"
                try:
                    self.db_path.rename(stale)
                    shutil.rmtree(stale, ignore_errors=True)
                except OSError:
                    pass
            print(f"  Removed existing database: {self.db_path}")

        print(f"  Creating Kùzu database at: {self.db_path}")
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.db = kuzu.Database(str(self.db_path))
        self.conn = kuzu.Connection(self.db)
        print("  Kùzu database opened successfully")

    def close(self) -> None:
        """Close the Kùzu database connection."""
        if self.conn:
            self.conn = None
        if self.db:
            self.db = None

    def create_node_table(self, name: str, schema: str) -> None:
        """Create a node table."""
        query = f"CREATE NODE TABLE IF NOT EXISTS {name} ({schema})"
        self.conn.execute(query)
        print(f"  Created node table: {name}")

    def create_rel_table(self, name: str, src: str, dst: str, props: str) -> None:
        """Create a relationship table."""
        props_str = f", {props}" if props else ""
        query = f"CREATE REL TABLE IF NOT EXISTS {name} (FROM {src} TO {dst}{props_str})"
        self.conn.execute(query)
        print(f"  Created rel table: {name} ({src} -> {dst})")

    def create_schema(self) -> None:
        """Create all node and relationship tables."""
        print("\n  Creating schema...")
        for name, schema in NODE_TABLES:
            self.create_node_table(name, schema)
        for name, src, dst, props in REL_TABLES:
            self.create_rel_table(name, src, dst, props)
        print("  Schema created successfully")

    def load_json(self, filename: str) -> List[Dict[str, Any]]:
        """Load a JSON file from the data directory."""
        path = self.data_root / "extracted" / filename
        if not path.exists():
            # Try semantic or derived
            for subdir in ["semantic", "derived"]:
                path = self.data_root / subdir / filename
                if path.exists():
                    break
        if not path.exists():
            # Semantic files are optional — skip warnings for them
            optional_files = {"responsibilities.json", "features.json", "file_semantics.json", "symbol_semantics.json"}
            if filename not in optional_files:
                print(f"  [WARN] File not found: {filename}")
            return []

        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else [data]

    def escape_value(self, value: Any) -> str:
        """Escape a value for Cypher insertion."""
        if value is None:
            return "NULL"
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, (int, float)):
            return str(value)
        if isinstance(value, str):
            # Escape single quotes and wrap in quotes
            escaped = value.replace("'", "''").replace("\\", "\\\\")
            return f"'{escaped}'"
        return f"'{str(value)}'"

    def insert_nodes(self, table: str, records: List, id_field: str = "id") -> int:
        """Insert node records into a table using CREATE.

        Uses graph_schema.project_node_for_kuzu() to project canonical fields
        into Kùzu columns, if a schema exists for the table.
        """
        if not records:
            return 0

        count = 0
        schema = get_node_schema(table)
        batch_size = 200
        batch_statements = []
        seen_ids = set()
        total_records = len(records)
        last_report = 0

        for record in records:
            if isinstance(record, str):
                projected = {"id": record}
            elif isinstance(record, dict):
                if schema:
                    projected = project_node_for_kuzu(table, record)
                    if not projected:
                        continue
                else:
                    id_value = record.get(id_field) or record.get("id")
                    if not id_value:
                        continue
                    projected = {"id": id_value}
            else:
                continue

            if "id" not in projected or not projected.get("id"):
                continue
            rid = projected["id"]
            if rid in seen_ids:
                continue
            seen_ids.add(rid)

            fields = []
            for key, value in projected.items():
                fields.append(f"{key}: {self.escape_value(value)}")
            props = "{" + ", ".join(fields) + "}"
            batch_statements.append(f"CREATE (n:{table} {props})")

            if len(batch_statements) >= batch_size:
                query = "; ".join(batch_statements)
                try:
                    self.conn.execute(query)
                    count += len(batch_statements)
                except Exception as e:
                    if count == 0:
                        print(f"    Error inserting into {table}: {e}")
                if count - last_report >= 5000:
                    pct = int(count / total_records * 100) if total_records else 0
                    print(f"    {count:,}/{total_records:,} {table} nodes ({pct}%)", flush=True)
                    last_report = count
                batch_statements = []

        # Flush remaining
        if batch_statements:
            query = "; ".join(batch_statements)
            try:
                self.conn.execute(query)
                count += len(batch_statements)
            except Exception as e:
                if count == 0:
                    print(f"    Error inserting into {table}: {e}")

        if count > 0:
            print(f"    {count:,} {table} nodes loaded", flush=True)
        return count

    def insert_relationships(
        self,
        table: str,
        src_table: str,
        dst_table: str,
        records: List[Dict],
        src_id_field: str,
        dst_id_field: str,
        extra_fields: Optional[List[str]] = None,
    ) -> int:
        """Insert relationship records."""
        if not records:
            return 0

        count = 0
        total = len(records)
        batch_queries = []
        last_report = 0

        for record in records:
            src_id = record.get(src_id_field)
            dst_id = record.get(dst_id_field)
            if not src_id or not dst_id:
                continue

            props = []
            if extra_fields:
                for field in extra_fields:
                    if field in record:
                        props.append(f"{field}: {self.escape_value(record[field])}")
            props_str = " {" + ", ".join(props) + "}" if props else ""

            query = (
                f"MATCH (s:{src_table} {{id: {self.escape_value(src_id)}}}), "
                f"(d:{dst_table} {{id: {self.escape_value(dst_id)}}}) "
                f"CREATE (s)-[:{table}{props_str}]->(d)"
            )
            batch_queries.append(query)

            if len(batch_queries) >= 200:
                combined = "; ".join(batch_queries)
                try:
                    self.conn.execute(combined)
                    count += len(batch_queries)
                except Exception:
                    # Fall back to one-at-a-time if batch fails
                    for q in batch_queries:
                        try:
                            self.conn.execute(q)
                            count += 1
                        except Exception:
                            pass
                if count - last_report >= 5000 and total > 0:
                    pct = int(count / total * 100)
                    print(f"    {count:,}/{total:,} {table} edges ({pct}%)", flush=True)
                    last_report = count
                batch_queries = []

        # Flush remaining
        if batch_queries:
            combined = "; ".join(batch_queries)
            try:
                self.conn.execute(combined)
                count += len(batch_queries)
            except Exception:
                for q in batch_queries:
                    try:
                        self.conn.execute(q)
                        count += 1
                    except Exception:
                        pass

        if count > 0 and total > 0:
            print(f"    {count:,} {table} edges loaded", flush=True)
        return count

    def project_project(self) -> int:
        """Load project manifest."""
        path = self.data_root / "extracted" / "project_manifest.json"
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                # Normalize: wrap in list and add project_id from project_name
                data["project_id"] = data.get("project_id", data.get("project_name", "ais-rts"))
                records = [data]
            else:
                records = data if isinstance(data, list) else [data]
            return self.insert_nodes("Project", records, "project_id")
        return 0

    def project_folders(self) -> int:
        """Load folders."""
        records = self.load_json("folders.json")
        return self.insert_nodes("Folder", records, "folder_id")

    def project_files(self) -> int:
        """Load files."""
        records = self.load_json("files.json")
        return self.insert_nodes("File", records, "file_id")

    def project_symbols(self) -> int:
        """Load symbols."""
        records = self.load_json("symbols.json")
        return self.insert_nodes("Symbol", records, "symbol_id")

    def project_imports(self) -> int:
        """Load imports."""
        records = self.load_json("imports.json")
        return self.insert_nodes("Import", records, "import_id")

    def project_config_keys(self) -> int:
        """Load config keys. ConfigKey uses 'config_key' as primary key."""
        records = self.load_json("config_keys.json")
        return self.insert_nodes("ConfigKey", records, "config_key")

    def project_data_entities(self) -> int:
        """Load data entities."""
        records = self.load_json("data_entities.json")
        # data_entities.json uses 'data_entity_id' not 'entity_id'
        return self.insert_nodes("DataEntity", records, "data_entity_id")

    def project_endpoints(self) -> int:
        """Load endpoints."""
        records = self.load_json("endpoints.json")
        return self.insert_nodes("Endpoint", records, "endpoint_id")

    def project_responsibilities(self) -> int:
        """Load responsibilities from semantic layer."""
        records = self.load_json("responsibilities.json")
        return self.insert_nodes("Responsibility", records, "responsibility_id")

    def project_features(self) -> int:
        """Load features from semantic layer."""
        records = self.load_json("features.json")
        return self.insert_nodes("Feature", records, "feature_id")

    def project_file_semantics(self) -> int:
        """Load file semantics from semantic layer."""
        records = self.load_json("file_semantics.json")
        return self.insert_nodes("FileSemantics", records, "file_semantic_id")

    def project_symbol_semantics(self) -> int:
        """Load symbol semantics from semantic layer."""
        records = self.load_json("symbol_semantics.json")
        return self.insert_nodes("SymbolSemantics", records, "symbol_semantic_id")

    def project_external_dependencies(self) -> int:
        """Load external dependencies from imports and external_dependencies.json."""
        # First try the dedicated file
        records = self.load_json("external_dependencies.json")
        if records:
            return self.insert_nodes("ExternalDependency", records, "dependency_id")

        # Derive from imports: collect unique top_level_package for external imports
        imports = self.load_json("imports.json")
        external_packages = set()
        for r in imports:
            pkg = r.get("top_level_package", "")
            classification = r.get("classification", "")
            if pkg and classification == "external":
                external_packages.add(pkg)

        if external_packages:
            # Convert to list of dicts with package_name field
            dep_records = [{"package_name": pkg} for pkg in sorted(external_packages)]
            return self.insert_nodes("ExternalDependency", dep_records, "package_name")
        return 0

    def project_config_usages(self) -> int:
        """Load config usages."""
        records = self.load_json("config_usages.json")
        return self.insert_nodes("ConfigUsage", records, "usage_id")

    def project_data_entity_usages(self) -> int:
        """Load data entity usages."""
        records = self.load_json("data_entity_usages.json")
        return self.insert_nodes("DataEntityUsage", records, "entity_usage_id")

    # ── Relationship Projections ────────────────────────────────────────────

    def project_file_folder_rels(self) -> int:
        """Project File → Folder BELONGS_TO relationships.
        Derives folder from file path (parent directory).
        """
        records = self.load_json("files.json")
        folders = self.load_json("folders.json")
        # Build folder path -> folder_id mapping
        folder_map = {f.get("path", ""): f["folder_id"] for f in folders}

        rels = []
        for r in records:
            file_path = r.get("path", "")
            # Get parent directory path
            parent_path = str(Path(file_path).parent) if file_path else ""
            if parent_path and parent_path in folder_map:
                rels.append({"file_id": r["file_id"], "folder_id": folder_map[parent_path]})
        return self.insert_relationships(
            "BELONGS_TO", "File", "Folder", rels, "file_id", "folder_id"
        )

    def project_folder_file_rels(self) -> int:
        """Project Folder → File CONTAINS relationships.
        Derives folder from file path (parent directory).
        """
        records = self.load_json("files.json")
        folders = self.load_json("folders.json")
        # Build folder path -> folder_id mapping
        folder_map = {f.get("path", ""): f["folder_id"] for f in folders}

        rels = []
        for r in records:
            file_path = r.get("path", "")
            parent_path = str(Path(file_path).parent) if file_path else ""
            if parent_path and parent_path in folder_map:
                rels.append({"folder_id": folder_map[parent_path], "file_id": r["file_id"]})
        return self.insert_relationships(
            "CONTAINS", "Folder", "File", rels, "folder_id", "file_id"
        )

    def project_file_symbol_rels(self) -> int:
        """Project File → Symbol DEFINES relationships."""
        records = self.load_json("symbols.json")
        rels = [
            {"file_id": r.get("file_id", ""), "symbol_id": r["symbol_id"]}
            for r in records
            if r.get("file_id")
        ]
        return self.insert_relationships(
            "DEFINES", "File", "Symbol", rels, "file_id", "symbol_id"
        )

    def project_file_import_rels(self) -> int:
        """Project File → Import IMPORTS relationships."""
        records = self.load_json("imports.json")
        # imports.json uses 'file_id' not 'source_file_id'
        rels = [
            {"file_id": r.get("file_id", ""), "import_id": r["import_id"]}
            for r in records
            if r.get("file_id")
        ]
        return self.insert_relationships(
            "IMPORTS", "File", "Import", rels, "file_id", "import_id"
        )

    def project_import_dependency_rels(self) -> int:
        """Project Import → ExternalDependency DEPENDS_ON_PKG relationships.
        Derives package_name from top_level_package (external imports only).
        """
        records = self.load_json("imports.json")
        rels = []
        for r in records:
            # Only external imports have a top_level_package
            pkg = r.get("top_level_package", "")
            classification = r.get("classification", "")
            if pkg and classification == "external":
                # Use the package name as the dependency ID (matches schema to_key)
                rels.append({"import_id": r["import_id"], "package_name": pkg})
        return self.insert_relationships(
            "DEPENDS_ON_PKG", "Import", "ExternalDependency", rels, "import_id", "package_name"
        )

    def project_file_endpoint_rels(self) -> int:
        """Project File → Endpoint BINDS_TO relationships."""
        records = self.load_json("endpoint_bindings.json")
        rels = [
            {
                "target_id": r.get("target_id", ""),
                "endpoint_id": r["endpoint_id"],
                "binding_type": r.get("binding_type", ""),
            }
            for r in records
        ]
        return self.insert_relationships(
            "BINDS_TO",
            "File",
            "Endpoint",
            rels,
            "target_id",
            "endpoint_id",
            ["binding_type"],
        )

    def project_file_config_rels(self) -> int:
        """Project File → ConfigKey USES_CONFIG relationships from config_usages.
        Schema: from_key='file_id', to_key='config_key'
        """
        records = self.load_json("config_usages.json")
        rels = []
        for r in records:
            file_id = r.get("file_id", "")
            config_key = r.get("config_key", "")
            if file_id and config_key:
                rels.append({
                    "file_id": file_id,
                    "config_key": config_key,  # Matches schema to_key
                    "usage_type": r.get("access_type", ""),
                    "line_number": r.get("start_line", 0),
                })
        return self.insert_relationships(
            "USES_CONFIG",
            "File",
            "ConfigKey",
            rels,
            "file_id",
            "config_key",  # Matches schema to_key
            ["usage_type", "line_number"],
        )

    def project_file_entity_rels(self) -> int:
        """Project File → DataEntity USES_ENTITY relationships from data_entity_usages.
        Schema: from_key='source_id', to_key='data_entity_id'
        """
        records = self.load_json("data_entity_usages.json")
        rels = []
        for r in records:
            source_id = r.get("source_id", "")
            data_entity_id = r.get("data_entity_id", "")
            if source_id and data_entity_id:
                rels.append({
                    "source_id": source_id,  # Matches schema from_key
                    "data_entity_id": data_entity_id,  # Matches schema to_key
                    "usage_type": r.get("usage_type", ""),
                    "line_number": r.get("line_number", 0),
                })
        return self.insert_relationships(
            "USES_ENTITY",
            "File",
            "DataEntity",
            rels,
            "source_id",  # Matches schema from_key
            "data_entity_id",  # Matches schema to_key
            ["usage_type", "line_number"],
        )

    def project_file_responsibility_rels(self) -> int:
        """Project File → Responsibility HAS_RESPONSIBILITY relationships.
        Responsibilities are linked via file_semantics.responsibility_ids array.
        """
        records = self.load_json("file_semantics.json")
        rels = []
        for r in records:
            file_id = r.get("file_id", "")
            resp_ids = r.get("responsibility_ids", [])
            if file_id and resp_ids:
                for resp_id in resp_ids:
                    rels.append({"file_id": file_id, "responsibility_id": resp_id})
        return self.insert_relationships(
            "HAS_RESPONSIBILITY", "File", "Responsibility", rels, "file_id", "responsibility_id"
        )

    def project_file_feature_rels(self) -> int:
        """Project File → Feature BELONGS_TO_FEATURE relationships.
        Features are linked via file_semantics.feature_ids array.
        """
        records = self.load_json("file_semantics.json")
        rels = []
        for r in records:
            file_id = r.get("file_id", "")
            feature_ids = r.get("feature_ids", [])
            if file_id and feature_ids:
                for feature_id in feature_ids:
                    rels.append({"file_id": file_id, "feature_id": feature_id})
        return self.insert_relationships(
            "BELONGS_TO_FEATURE", "File", "Feature", rels, "file_id", "feature_id"
        )

    def project_file_semantics_rels(self) -> int:
        """Project File → FileSemantics HAS_SEMANTICS relationships."""
        records = self.load_json("file_semantics.json")
        rels = [
            {"file_id": r.get("file_id", ""), "file_semantic_id": r["file_semantic_id"]}
            for r in records
            if r.get("file_id")
        ]
        return self.insert_relationships(
            "HAS_SEMANTICS", "File", "FileSemantics", rels, "file_id", "file_semantic_id"
        )

    def project_symbol_semantics_rels(self) -> int:
        """Project Symbol → SymbolSemantics SYMBOL_HAS_SEMANTICS relationships."""
        records = self.load_json("symbol_semantics.json")
        rels = [
            {"symbol_id": r.get("symbol_id", ""), "symbol_semantic_id": r["symbol_semantic_id"]}
            for r in records
            if r.get("symbol_id")
        ]
        return self.insert_relationships(
            "SYMBOL_HAS_SEMANTICS",
            "Symbol",
            "SymbolSemantics",
            rels,
            "symbol_id",
            "symbol_semantic_id",
        )

    def project_likely_impacts(self) -> int:
        """Project File → File LIKELY_IMPACTS from derived relationships."""
        records = self.load_json("impact_relationships.json")
        rels = [
            {
                "source_id": r.get("source_id", ""),
                "target_id": r.get("target_id", ""),
                "strength": r.get("strength", 0.5),
                "reason": r.get("reason", ""),
                "relationship_id": r.get("relationship_id", ""),
            }
            for r in records
            if r.get("source_id") and r.get("target_id")
        ]
        return self.insert_relationships(
            "LIKELY_IMPACTS",
            "File",
            "File",
            rels,
            "source_id",
            "target_id",
            ["strength", "reason", "relationship_id"],
        )

    def project_file_dependencies(self) -> int:
        """Project File → File DEPENDS_ON_FILE from resolved dependencies."""
        records = self.load_json("resolved_dependencies.json")
        rels = [
            {
                "source_id": r.get("source_id", ""),
                "target_id": r.get("target_id", ""),
                "relationship_id": r.get("relationship_id", ""),
            }
            for r in records
            if r.get("source_id") and r.get("target_id")
        ]
        return self.insert_relationships(
            "DEPENDS_ON_FILE",
            "File",
            "File",
            rels,
            "source_id",
            "target_id",
            ["relationship_id"],
        )

    def project_calls(self) -> int:
        """Project File → File CALLS relationships from extracted calls.json.
        
        Each call record has: call_id, file_id, caller_qualified_name,
        callee_expression, callee_qualified_name, start_line.
        
        The edge connects file A (where the call happens) to file B
        (where the callee is defined), based on symbol resolution.
        For now, we create File→File edges using file_id as both source
        and the callee resolution target. When a callee can be resolved
        to a known file_id via the graph, we use that; otherwise self-referencing
        edges are skipped.
        """
        calls = self.load_json("calls.json")
        if not calls:
            return 0

        # Build caller file → callee file mapping via symbol resolution
        # First, load all symbols to resolve callee names to file_ids
        symbols = self.load_json("symbols.json")
        name_to_file: Dict[str, str] = {}
        for s in symbols:
            qname = s.get("qualified_name", "")
            if qname:
                name_to_file[qname] = s.get("file_id", "")

        rels = []
        for c in calls:
            caller_file = c.get("file_id", "")
            callee_qname = c.get("callee_qualified_name", "")

            # Try to resolve callee to a file via symbol lookup
            target_file = ""
            if callee_qname and callee_qname in name_to_file:
                target_file = name_to_file[callee_qname]

            # If callee is external (no file_id resolution), skip
            if not target_file:
                continue

            # Don't create self-referencing edges unless it's a recursive call pattern
            if caller_file == target_file:
                continue

            rels.append({
                "file_id": caller_file,
                "target_id": target_file,
                "caller_qualified_name": c.get("caller_qualified_name", ""),
                "callee_expression": c.get("callee_expression", ""),
                "callee_qualified_name": callee_qname,
                "start_line": c.get("start_line", 0),
            })

        return self.insert_relationships(
            "CALLS",
            "File",
            "File",
            rels,
            "file_id",
            "target_id",
            ["caller_qualified_name", "callee_expression", "callee_qualified_name", "start_line"],
        )

    # ── Main Projection ─────────────────────────────────────────────────────

    def project_all(self, graph_mode: str = "standard") -> Dict[str, int]:
        """Run graph projection pipeline.

        Modes:
          minimal: factual/core relationships only
          standard: minimal + structural derived relationships (default)
          full: includes broad inferred LIKELY_IMPACTS edges

        LIKELY_IMPACTS is intentionally excluded from standard because real
        projects can produce millions of weak inferred edges, turning Phase 12
        into bulk ingestion rather than scope intelligence.
        """
        stats = {}

        print("\n  Loading node tables...")
        stats["Project"] = self.project_project()
        stats["Folder"] = self.project_folders()
        stats["File"] = self.project_files()
        stats["Symbol"] = self.project_symbols()
        stats["Import"] = self.project_imports()
        stats["ConfigKey"] = self.project_config_keys()
        stats["DataEntity"] = self.project_data_entities()
        stats["Endpoint"] = self.project_endpoints()
        stats["Responsibility"] = self.project_responsibilities()
        stats["Feature"] = self.project_features()
        stats["FileSemantics"] = self.project_file_semantics()
        stats["SymbolSemantics"] = self.project_symbol_semantics()
        stats["ExternalDependency"] = self.project_external_dependencies()
        stats["ConfigUsage"] = self.project_config_usages()
        stats["DataEntityUsage"] = self.project_data_entity_usages()

        print("\n  Loading relationship tables...")
        stats["BELONGS_TO"] = self.project_file_folder_rels()
        stats["CONTAINS"] = self.project_folder_file_rels()
        stats["DEFINES"] = self.project_file_symbol_rels()
        stats["IMPORTS"] = self.project_file_import_rels()
        stats["DEPENDS_ON_PKG"] = self.project_import_dependency_rels()
        stats["BINDS_TO"] = self.project_file_endpoint_rels()
        stats["USES_CONFIG"] = self.project_file_config_rels()
        stats["USES_ENTITY"] = self.project_file_entity_rels()
        stats["HAS_RESPONSIBILITY"] = self.project_file_responsibility_rels()
        stats["BELONGS_TO_FEATURE"] = self.project_file_feature_rels()
        stats["HAS_SEMANTICS"] = self.project_file_semantics_rels()
        stats["SYMBOL_HAS_SEMANTICS"] = self.project_symbol_semantics_rels()
        if graph_mode in {"standard", "full"}:
            stats["DEPENDS_ON_FILE"] = self.project_file_dependencies()
        else:
            stats["DEPENDS_ON_FILE"] = 0

        # Sprint 3: CALLS edge projection (File→File from function call extraction)
        if graph_mode in {"standard", "full"}:
            stats["CALLS"] = self.project_calls()
        else:
            stats["CALLS"] = 0

        if graph_mode == "full":
            stats["LIKELY_IMPACTS"] = self.project_likely_impacts()
        else:
            stats["LIKELY_IMPACTS"] = 0
            print("    Skipped LIKELY_IMPACTS edges (use --graph-mode full to include)", flush=True)

        return stats


def main():
    parser = argparse.ArgumentParser(description="Project canonical JSON records into Kùzu graph database")
    parser.add_argument(
        "--data-root",
        type=str,
        default=".ais-rts/data",
        help="Path to data directory (default: .ais-rts/data)",
    )
    parser.add_argument(
        "--db-path",
        type=str,
        default=".ais-rts/data/graph/graph.kuzudb",
        help="Path to Kùzu database directory (default: .ais-rts/data/graph/graph.kuzudb)",
    )
    parser.add_argument(
        "--graph-mode",
        choices=["minimal", "standard", "full"],
        default="standard",
        help="Projection mode: minimal/core, standard/structural (default), or full including LIKELY_IMPACTS",
    )

    args = parser.parse_args()
    start_time = time.time()

    print("=" * 60)
    print("  Phase 12 — Kùzu Projection")
    print("=" * 60)
    print(f"  Data root: {args.data_root}")
    print(f"  Database path: {args.db_path}")
    print(f"  Graph mode: {args.graph_mode}")

    projector = KuzuProjection(args.db_path, args.data_root)

    try:
        projector.open(recreate=True)
        projector.create_schema()

        print("\n  Projecting data into graph...")
        stats = projector.project_all(args.graph_mode)

        elapsed = time.time() - start_time

        print("\n" + "=" * 60)
        print("  Projection complete!")
        print(f"  Time: {elapsed:.1f}s")
        print(f"  Database: {args.db_path}")
        print("\n  Node/Rel counts:")
        for name, count in sorted(stats.items()):
            print(f"    {name}: {count} records")
        print("=" * 60)

    finally:
        projector.close()


if __name__ == "__main__":
    main()