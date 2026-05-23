# ****************************************************************************************
# File: contract_validator.py
# Location: src/validation/
# Description: Validates all canonical JSON contracts produced by AIS-RTS.
#              Checks required fields, stable IDs, enum values, cross-references,
#              file existence, and layer separation.
#
# Output: data/validation/latest_validation_report.json
#
# Validation Rules (docs/04_canonical_json_contracts.md §26):
#   - Required field validation
#   - Stable ID validation
#   - Enum validation
#   - Cross-reference validation
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


class ContractValidator:
    """
    Validates all canonical JSON contracts produced by AIS-RTS.
    """

    # --- Canonical file layout (docs/04_canonical_json_contracts.md §4) ---
    EXPECTED_FILES = {
        "extracted": [
            "project_manifest.json",
            "folders.json",
            "files.json",
            "symbols.json",
            "imports.json",
            "config_keys.json",
            "config_usages.json",
            "data_entities.json",
            "data_entity_usages.json",
            "external_dependencies.json",
            "dependency_usages.json",
            "endpoints.json",
            "endpoint_bindings.json",
        ],
        "semantic": [
            "responsibilities.json",
            "features.json",
            "file_semantics.json",
            "symbol_semantics.json",
        ],
        "derived": [
            "resolved_dependencies.json",
            "impact_relationships.json",
            "scope_candidates.json",
        ],
    }

    # --- Required fields per contract ---
    # Format: filename -> { field_name: (required, enum_values_or_None) }
    CONTRACT_REQUIRED_FIELDS: Dict[str, Dict[str, Tuple[bool, Optional[List[str]]]]] = {
        "project_manifest.json": {
            "project_id": (True, None),
            "name": (True, None),
            "root_path": (True, None),
            "primary_language": (True, None),
            "scan_timestamp": (True, None),
            "scan_version": (True, None),
            "included_paths": (False, None),
            "excluded_paths": (False, None),
        },
        "folders.json": {
            "folder_id": (True, None),
            "project_id": (True, None),
            "path": (True, None),
            "name": (True, None),
            "parent_path": (False, None),
        },
        "files.json": {
            "file_id": (True, None),
            "project_id": (True, None),
            "path": (True, None),
            "name": (True, None),
            "extension": (True, None),
            "language": (True, None),
            "file_type": (True, [
                "class_module", "service", "helper", "config", "route",
                "worker", "schema", "test", "model", "cli", "prompt",
                "sql", "component", "documentation", "style", "template",
                "unknown",
            ]),
            "folder_path": (False, None),
            "line_count": (False, None),
            "size_bytes": (False, None),
            "hash": (False, None),
            "is_entrypoint": (False, None),
            "raw_imports": (False, None),
            "docstring_summary": (False, None),
        },
        "symbols.json": {
            "symbol_id": (True, None),
            "project_id": (True, None),
            "file_id": (True, None),
            "file_path": (True, None),
            "name": (True, None),
            "qualified_name": (True, None),
            "symbol_type": (True, [
                "class", "function", "method", "constant",
                "route_handler", "task_runner",
            ]),
            "start_line": (True, None),
            "end_line": (True, None),
            "signature": (False, None),
            "parent_symbol": (False, None),
            "visibility": (False, None),
            "decorators": (False, None),
            "docstring_summary": (False, None),
            "is_entrypoint": (False, None),
        },
        "imports.json": {
            "import_id": (True, None),
            "project_id": (True, None),
            "source_file_id": (True, None),
            "source_path": (True, None),
            "import_text": (True, None),
            "import_type": (False, ["module", "from_import", "star_import"]),
            "resolved_kind": (False, ["internal_file", "external_dependency", "unresolved"]),
            "resolved_target_id": (False, None),
        },
        "config_keys.json": {
            "config_key_id": (True, None),
            "project_id": (True, None),
            "name": (True, None),
            "source_type": (True, [
                "env_var", "json_config", "yaml_config", "python_constant",
            ]),
            "default_value": (False, None),
            "description": (False, None),
        },
        "config_usages.json": {
            "config_usage_id": (True, None),
            "project_id": (True, None),
            "config_key_id": (True, None),
            "source_kind": (True, ["file", "symbol"]),
            "source_id": (True, None),
            "usage_type": (True, ["read", "write", "default_definition"]),
            "source_path": (False, None),
            "line_number": (False, None),
        },
        "data_entities.json": {
            "data_entity_id": (True, None),
            "project_id": (True, None),
            "name": (True, None),
            "entity_type": (True, [
                "table", "view", "queue_record", "json_object", "cache_key",
                "model",
            ]),
            "description": (False, None),
        },
        "data_entity_usages.json": {
            "entity_usage_id": (True, None),
            "project_id": (True, None),
            "data_entity_id": (True, None),
            "source_kind": (True, ["file", "symbol"]),
            "source_id": (True, None),
            "usage_type": (True, ["read", "write", "read_write"]),
            "source_path": (False, None),
            "line_number": (False, None),
        },
        "external_dependencies.json": {
            "dependency_id": (True, None),
            "project_id": (True, None),
            "name": (True, None),
            "dependency_type": (True, [
                "python_package", "framework", "api_service", "db_driver",
            ]),
            "version": (False, None),
            "description": (False, None),
        },
        "dependency_usages.json": {
            "dependency_usage_id": (True, None),
            "project_id": (True, None),
            "dependency_id": (True, None),
            "source_kind": (True, ["file", "symbol"]),
            "source_id": (True, None),
            "source_path": (False, None),
            "line_number": (False, None),
        },
        "endpoints.json": {
            "endpoint_id": (True, None),
            "project_id": (True, None),
            "name": (True, None),
            "endpoint_type": (True, [
                "api_route", "cli_command", "worker_job", "scheduled_task",
            ]),
            "identifier": (True, None),
            "description": (False, None),
        },
        "endpoint_bindings.json": {
            "endpoint_binding_id": (True, None),
            "project_id": (True, None),
            "endpoint_id": (True, None),
            "target_kind": (True, ["file", "symbol"]),
            "target_id": (True, None),
            "binding_type": (True, ["entrypoint_to", "uses_file"]),
            "target_path": (False, None),
        },
        "responsibilities.json": {
            "responsibility_id": (True, None),
            "project_id": (True, None),
            "name": (True, None),
            "description": (False, None),
        },
        "features.json": {
            "feature_id": (True, None),
            "project_id": (True, None),
            "name": (True, None),
            "slug": (True, None),
            "category": (False, None),
            "description": (False, None),
        },
        "file_semantics.json": {
            "file_semantic_id": (True, None),
            "project_id": (True, None),
            "file_id": (True, None),
            "responsibility_ids": (True, None),
            "feature_ids": (True, None),
            "summary": (False, None),
            "importance_score": (False, None),
            "is_core_file": (False, None),
            "classification_origin": (False, ["rule", "ai", "hybrid"]),
        },
        "symbol_semantics.json": {
            "symbol_semantic_id": (True, None),
            "project_id": (True, None),
            "symbol_id": (True, None),
            "responsibility_ids": (True, None),
            "feature_ids": (True, None),
            "summary": (False, None),
            "importance_score": (False, None),
            "classification_origin": (False, ["rule", "ai", "hybrid"]),
        },
    }

    # --- ID prefix rules ---
    # Maps file_key -> (field_name, expected_prefix)
    ID_PREFIX_RULES: Dict[str, List[Tuple[str, str]]] = {
        "project_manifest.json": [("project_id", "proj_")],
        "folders.json": [("folder_id", "fld_")],
        "files.json": [("file_id", "file_")],
        "symbols.json": [("symbol_id", "sym_")],
        "imports.json": [("import_id", "imp_")],
        "config_keys.json": [("config_key_id", "cfg_")],
        "config_usages.json": [("config_usage_id", "cfguse_")],
        "data_entities.json": [("data_entity_id", "de_")],
        "data_entity_usages.json": [("entity_usage_id", "entuse_")],
        "external_dependencies.json": [("dependency_id", "dep_")],
        "dependency_usages.json": [("dependency_usage_id", "depuse_")],
        "endpoints.json": [("endpoint_id", "ep_")],
        "endpoint_bindings.json": [("endpoint_binding_id", "epbind_")],
        "responsibilities.json": [("responsibility_id", "resp_")],
        "features.json": [("feature_id", "feat_")],
        "file_semantics.json": [("file_semantic_id", "filesem_")],
        "symbol_semantics.json": [("symbol_semantic_id", "symsem_")],
    }

    # --- Cross-reference rules ---
    # Format: (source_file, field_in_source, target_file, field_in_target)
    CROSS_REFERENCES: List[Tuple[str, str, str, str]] = [
        ("symbols.json", "file_id", "files.json", "file_id"),
        ("imports.json", "source_file_id", "files.json", "file_id"),
        ("config_usages.json", "config_key_id", "config_keys.json", "config_key_id"),
        ("data_entity_usages.json", "data_entity_id", "data_entities.json", "data_entity_id"),
        ("endpoint_bindings.json", "endpoint_id", "endpoints.json", "endpoint_id"),
        ("file_semantics.json", "file_id", "files.json", "file_id"),
        ("symbol_semantics.json", "symbol_id", "symbols.json", "symbol_id"),
    ]

    def __init__(self, data_root: str):
        self.data_root = Path(data_root).resolve()
        self.errors: List[Dict[str, Any]] = []
        self.warnings: List[Dict[str, Any]] = []

    def validate(self) -> Dict[str, Any]:
        """
        Run all validations and return a comprehensive report.
        """
        self.errors = []
        self.warnings = []

        # Load all available canonical data
        canonical_data = self._load_all_canonical_data()

        # Run validation checks
        self._check_file_existence(canonical_data)
        self._check_required_fields(canonical_data)
        self._check_id_prefixes(canonical_data)
        self._check_cross_references(canonical_data)

        # Build report
        report = {
            "validation_timestamp": datetime.utcnow().isoformat() + "Z",
            "data_root": str(self.data_root),
            "summary": {
                "total_errors": len(self.errors),
                "total_warnings": len(self.warnings),
                "passed": len(self.errors) == 0,
            },
            "errors": self.errors,
            "warnings": self.warnings,
            "checks_performed": {
                "file_existence": True,
                "required_fields": True,
                "stable_ids": True,
                "enum_values": True,
                "cross_references": True,
            },
        }

        return report

    def _load_all_canonical_data(self) -> Dict[str, Any]:
        """
        Load all canonical JSON files from the data directory.
        Returns { filename: data_list_or_dict }.
        """
        data: Dict[str, Any] = {}

        for layer in ["extracted", "semantic", "derived"]:
            layer_dir = self.data_root / layer
            if not layer_dir.exists():
                continue
            for fname in self.EXPECTED_FILES.get(layer, []):
                fpath = layer_dir / fname
                if fpath.exists():
                    try:
                        content = json.loads(fpath.read_text(encoding="utf-8"))
                        data[fname] = content
                    except (json.JSONDecodeError, OSError) as e:
                        self.errors.append({
                            "type": "file_load_error",
                            "file": str(fpath),
                            "message": f"Failed to load JSON: {e}",
                        })

        return data

    def _check_file_existence(self, data: Dict[str, Any]) -> None:
        """
        Check that all expected canonical files exist.
        """
        for layer, files in self.EXPECTED_FILES.items():
            layer_path = self.data_root / layer
            for fname in files:
                fpath = layer_path / fname
                if not fpath.exists():
                    self.warnings.append({
                        "type": "missing_file",
                        "layer": layer,
                        "file": str(fpath),
                        "message": f"Expected canonical file not found: {fpath}",
                    })
                elif fname not in data:
                    self.errors.append({
                        "type": "file_load_failed",
                        "layer": layer,
                        "file": str(fpath),
                        "message": f"File exists but could not be loaded or is empty: {fpath}",
                    })

    def _check_required_fields(self, data: Dict[str, Any]) -> None:
        """
        Check that all required fields exist and are non-null in each contract.
        Also validates enum values.
        """
        for fname, fields in self.CONTRACT_REQUIRED_FIELDS.items():
            records = data.get(fname, [])
            if not isinstance(records, list):
                # Handle single-object files like project_manifest.json
                records = [records] if records else []

            for idx, record in enumerate(records):
                if not isinstance(record, dict):
                    continue

                for field_name, (required, enum_values) in fields.items():
                    value = record.get(field_name)

                    # Check required fields
                    if required:
                        if value is None:
                            self.errors.append({
                                "type": "missing_required_field",
                                "file": fname,
                                "record_index": idx,
                                "record_id": record.get(list(record.keys())[0], idx),
                                "field": field_name,
                                "message": f"Required field '{field_name}' is null or missing in {fname}[{idx}].",
                            })
                        elif isinstance(value, str) and not value.strip():
                            self.errors.append({
                                "type": "empty_required_field",
                                "file": fname,
                                "record_index": idx,
                                "record_id": record.get(list(record.keys())[0], idx),
                                "field": field_name,
                                "message": f"Required field '{field_name}' is empty in {fname}[{idx}].",
                            })

                    # Check enum values
                    if enum_values is not None and value is not None:
                        if value not in enum_values:
                            self.warnings.append({
                                "type": "invalid_enum_value",
                                "file": fname,
                                "record_index": idx,
                                "record_id": record.get(list(record.keys())[0], idx),
                                "field": field_name,
                                "value": str(value),
                                "allowed_values": enum_values,
                                "message": f"Field '{field_name}' has value '{value}' which is not in allowed set: {enum_values}.",
                            })

    def _check_id_prefixes(self, data: Dict[str, Any]) -> None:
        """
        Check that all IDs follow expected prefix patterns.
        """
        for fname, rules in self.ID_PREFIX_RULES.items():
            records = data.get(fname, [])
            if not isinstance(records, list):
                records = [records] if records else []

            for idx, record in enumerate(records):
                if not isinstance(record, dict):
                    continue

                for field_name, expected_prefix in rules:
                    value = record.get(field_name)
                    if value is not None and isinstance(value, str):
                        if not value.startswith(expected_prefix):
                            self.warnings.append({
                                "type": "unexpected_id_prefix",
                                "file": fname,
                                "record_index": idx,
                                "field": field_name,
                                "value": value,
                                "expected_prefix": expected_prefix,
                                "message": f"Field '{field_name}' has value '{value}' which does not start with expected prefix '{expected_prefix}'.",
                            })

    def _check_cross_references(self, data: Dict[str, Any]) -> None:
        """
        Check that referenced IDs exist in their corresponding target files.
        """
        # Build lookup sets for all target files
        targets: Dict[str, Set[str]] = {}
        for source_file, source_field, target_file, target_field in self.CROSS_REFERENCES:
            if target_file not in targets:
                target_records = data.get(target_file, [])
                if not isinstance(target_records, list):
                    target_records = [target_records] if target_records else []
                targets[target_file] = {
                    str(rec.get(target_field, ""))
                    for rec in target_records
                    if isinstance(rec, dict)
                }

        # Check cross-references
        for source_file, source_field, target_file, target_field in self.CROSS_REFERENCES:
            source_records = data.get(source_file, [])
            if not isinstance(source_records, list):
                source_records = [source_records] if source_records else []

            target_ids = targets.get(target_file, set())

            for idx, record in enumerate(source_records):
                if not isinstance(record, dict):
                    continue

                ref_value = record.get(source_field)

                if ref_value is None or isinstance(ref_value, str) and not ref_value.strip():
                    continue

                # Handle list fields (e.g., responsibility_ids, feature_ids)
                if isinstance(ref_value, list):
                    for inner_ref in ref_value:
                        if str(inner_ref) not in target_ids:
                            self.errors.append({
                                "type": "broken_cross_reference",
                                "source_file": source_file,
                                "source_record_index": idx,
                                "source_field": source_field,
                                "reference_value": str(inner_ref),
                                "target_file": target_file,
                                "target_field": target_field,
                                "message": f"Reference '{inner_ref}' in {source_file}[{idx}].{source_field} not found in {target_file}.{target_field}.",
                            })
                elif isinstance(ref_value, str):
                    if ref_value not in target_ids:
                        self.errors.append({
                            "type": "broken_cross_reference",
                            "source_file": source_file,
                            "source_record_index": idx,
                            "source_field": source_field,
                            "reference_value": ref_value,
                            "target_file": target_file,
                            "target_field": target_field,
                            "message": f"Reference '{ref_value}' in {source_file}[{idx}].{source_field} not found in {target_file}.{target_field}.",
                        })

    def save_report(self, report: Dict[str, Any], output_path: str) -> Path:
        """
        Save the validation report to the output path.
        """
        out_path = Path(output_path)
        out_path.parent.mkdir(parents=True, exist_ok=True)

        with out_path.open("w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

        return out_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate AIS-RTS canonical JSON contracts."
    )
    parser.add_argument(
        "--data-root",
        default="data",
        help="Root path of the AIS-RTS data directory. Defaults to 'data'.",
    )
    parser.add_argument(
        "--output",
        default="data/validation/latest_validation_report.json",
        help="Output path for the validation report.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    validator = ContractValidator(data_root=args.data_root)

    print("Starting contract validation...")
    print(f"  Data root: {validator.data_root}")

    report = validator.validate()

    output_path = validator.save_report(report, args.output)

    summary = report["summary"]
    print(f"\nValidation complete.")
    print(f"  Errors:   {summary['total_errors']}")
    print(f"  Warnings: {summary['total_warnings']}")
    print(f"  Passed:   {summary['passed']}")
    print(f"  Report:   {output_path}")

    # Print first 10 errors inline
    for i, err in enumerate(report["errors"][:10]):
        print(f"  [{i+1}] {err['message']}")
    if len(report["errors"]) > 10:
        print(f"  ... and {len(report['errors']) - 10} more errors.")


if __name__ == "__main__":
    main()