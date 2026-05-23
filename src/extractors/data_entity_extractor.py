# ****************************************************************************************
# File: data_entity_extractor.py
# Location: extractors/
# Description: Extracts data entity references (SQL tables, ORM models, etc.) from
#              Python source files using regex. Designed for AIS-RTS scope intelligence.
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
#
# Configuration:
#   - project_root: Root directory of the scanned project.
#   - files_metadata: File discovery metadata, including file_id, path, and extension.
#
# Dependencies:
#   - Python standard library: re, hashlib, json, pathlib, typing
#
# Usage:
#   python3 data_entity_extractor.py
#
# Notes:
#   - Detects SQL table names (FROM/JOIN/INSERT/UPDATE/DELETE).
#   - Detects common ORM patterns (e.g., Model.query, db.session.add(Model)).
#   - Produces data_entities.json and data_entity_usages.json.
# ****************************************************************************************

import re
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


class DataEntityExtractor:
    """
    Extracts data entities (tables, models, etc.) and their usages from Python files.
    """

    def __init__(self, project_root: str, files_metadata: List[Dict[str, Any]], project_id: str = "unknown"):
        self.project_root = Path(project_root).resolve()
        self.files_metadata = files_metadata
        self.project_id = project_id
        
        # Patterns for detection
        # 1. SQL Table Names: Look for keywords followed by a name (simplified)
        # Matches: FROM `table`, JOIN table, INSERT INTO table, UPDATE table, DELETE FROM table
        self.sql_pattern = re.compile(
            r"(?:FROM|JOIN|INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+[`\"']?([a-zA-Z0-9_]+)[`\"']?",
            re.IGNORECASE
        )

        # 2. ORM Model Patterns: Look for common patterns like Model.query or db.session.add(Model)
        # Matches: User.query, db.session.add(User), session.query(User), etc.
        # This is a heuristic: looking for Capitalized words that look like classes being used in DB contexts
        self.orm_pattern = re.compile(
            r"(?:db\.session\.(?:add|delete|query|refresh|commit)|(?:query|session|db)\.query)\s*\(\s*([A-Z][a-zA-Z0-9_]+)",
            re.IGNORECASE
        )
        # Also match: Model.query, Model.filter, etc.
        self.orm_attr_pattern = re.compile(
            r"([A-Z][a-zA-Z0-9_]+)\.(?:query|filter|get|all|first|order_by)",
            re.IGNORECASE
        )

        self.entities: Dict[str, Dict[str, Any]] = {}  # entity_name -> metadata
        self.usages: List[Dict[str, Any]] = []
        self.errors: List[Dict[str, Any]] = []

    def _make_entity_id(self, name: str) -> str:
        return f"de_{hashlib.sha1(name.encode('utf-8')).hexdigest()[:12]}"

    def _make_usage_id(self, entity_id: str, file_id: str, line: int) -> str:
        raw = f"{entity_id}:{file_id}:{line}"
        return f"entuse_{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12]}"

    def _record_entity(self, name: str, entity_type: str):
        if name not in self.entities:
            entity_id = self._make_entity_id(name)
            self.entities[name] = {
                "data_entity_id": entity_id,
                "project_id": self.project_id,
                "name": name,
                "entity_type": entity_type,
                "description": f"Detected via regex as {entity_type}"
            }

    def _record_usage(self, entity_name: str, file_info: Dict[str, Any], line: int):
        if entity_name not in self.entities:
            # If we found a usage but haven't defined the entity yet, 
            # we'll treat it as a generic 'table' or 'model'
            self._record_entity(entity_name, "table")

        entity = self.entities[entity_name]
        file_id = file_info["file_id"]
        file_path = file_info["path"]
        
        usage_id = self._make_usage_id(entity["data_entity_id"], file_id, line)
        
        self.usages.append({
            "entity_usage_id": usage_id,
            "project_id": self.project_id,
            "data_entity_id": entity["data_entity_id"],
            "source_kind": "file",
            "source_id": file_id,
            "source_path": file_path,
            "usage_type": "read",
            "line_number": line
        })

    def extract(self) -> List[Dict[str, Any]]:
        for file_info in self.files_metadata:
            if file_info.get("extension") != ".py":
                continue

            rel_path = file_info.get("path")
            if not rel_path:
                continue

            file_path = self.project_root / rel_path
            if file_path.exists():
                self._process_file(file_path, file_info)

        return self.usages

    def _process_file(self, file_path: Path, file_info: Dict[str, Any]) -> None:
        try:
            source = file_path.read_text(encoding="utf-8", errors="replace")
            lines = source.splitlines()

            for i, line in enumerate(lines):
                line_num = i + 1

                # Check SQL patterns
                for match in self.sql_pattern.finditer(line):
                    table_name = match.group(1)
                    self._record_entity(table_name, "table")
                    self._record_usage(table_name, file_info, line_num)

                # Check ORM patterns
                for match in self.orm_pattern.finditer(line):
                    model_name = match.group(1)
                    self._record_entity(model_name, "model")
                    self._record_usage(model_name, file_info, line_num)

                for match in self.orm_attr_pattern.finditer(line):
                    model_name = match.group(1)
                    self._record_entity(model_name, "model")
                    self._record_usage(model_name, file_info, line_num)

        except Exception as e:
            self.errors.append({
                "file_id": file_info.get("file_id"),
                "file_path": file_info.get("path", str(file_path)),
                "error_type": type(e).__name__,
                "error_message": str(e),
            })
            print(f"Error processing {file_path}: {e}")

    def save(self, output_dir: str) -> Path:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        # Save entities
        with open(out_path / "data_entities.json", "w", encoding="utf-8") as f:
            json.dump(list(self.entities.values()), f, indent=2)

        # Save usages
        with open(out_path / "data_entity_usages.json", "w", encoding="utf-8") as f:
            json.dump(self.usages, f, indent=2)

        # Save errors
        if self.errors:
            with open(out_path / "data_entity_errors.json", "w", encoding="utf-8") as f:
                json.dump(self.errors, f, indent=2)

        return out_path


if __name__ == "__main__":
    files_path = Path("data/extracted/files.json")
    manifest_path = Path("data/extracted/project_manifest.json")

    if not files_path.exists():
        print("Error: files.json not found. Run discovery first.")
    else:
        # Load project manifest to extract project_id
        project_id = "unknown"
        if manifest_path.exists():
            try:
                with manifest_path.open("r", encoding="utf-8") as f:
                    manifest = json.load(f)
                project_id = manifest.get("project_id", manifest.get("project_name", "unknown"))
            except Exception as e:
                print(f"Warning: Could not read manifest: {e}")

        with files_path.open("r", encoding="utf-8") as f:
            files_data = json.load(f)

        extractor = DataEntityExtractor(".", files_data, project_id=project_id)
        print("Starting data entity extraction...")
        usages = extractor.extract()
        output_path = extractor.save("data/extracted")
        print(f"Extraction complete. Found {len(extractor.entities)} unique entities.")
        print(f"Total usages found: {len(usages)}")
        print(f"Errors found: {len(extractor.errors)}")
        print(f"Results saved to {output_path}/")
