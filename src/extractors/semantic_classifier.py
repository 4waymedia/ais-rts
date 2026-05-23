# ****************************************************************************************
# File: semantic_classifier.py
# Location: src/extractors/
# Description: Adds semantic labels to files for AIS-RTS scope intelligence.
#              Produces responsibility, feature area, importance, and core-file signals.
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
#
# Configuration:
#   - project_root: Root directory of the scanned project.
#   - input: JSON file containing file metadata or file type classifications.
#   - output: Output directory or JSON output path.
#
# Dependencies:
#   - Python standard library: argparse, json, re, pathlib, typing
#
# Usage:
#   python src/extractors/semantic_classifier.py \
#       --project-root . \
#       --input data/extracted/file_type_classifications.json \
#       --output data/semantic/semantic_labels.json
#
# Notes:
#   - This script is deterministic and rule-based.
#   - It can read either a plain list of file records or wrapped JSON objects containing:
#       - files
#       - files_metadata
#       - classifications
#   - If --output points to a directory, semantic_labels.json is written inside it.
# ****************************************************************************************

import argparse
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class SemanticClassifier:
    """
    Adds semantic labels to discovered/classified project files.
    """

    RESPONSIBILITY_PATTERNS: Dict[str, List[Tuple[str, str]]] = {
        "test": [
            ("test", "test_coverage"),
            ("spec", "test_coverage"),
            ("fixture", "test_fixture_data"),
            ("mock", "test_mocking"),
            ("e2e", "end_to_end_test_coverage"),
            ("integration", "integration_test_coverage"),
            ("unit", "unit_test_coverage"),
        ],
        "config": [
            ("config", "configuration_management"),
            ("settings", "settings_management"),
            ("env", "environment_configuration"),
            ("environment", "environment_configuration"),
            ("constants", "constant_definitions"),
            ("requirements", "dependency_configuration"),
            ("pyproject", "project_configuration"),
        ],
        "service": [
            ("manager", "orchestration"),
            ("handler", "request_handling"),
            ("controller", "business_logic"),
            ("repository", "data_access"),
            ("database", "data_persistence"),
            ("db", "data_persistence"),
            ("store", "data_persistence"),
            ("service", "business_logic"),
            ("client", "external_service_client"),
        ],
        "route": [
            ("api", "api_gateway"),
            ("endpoint", "endpoint_routing"),
            ("router", "request_routing"),
            ("route", "request_routing"),
        ],
        "worker": [
            ("worker", "background_processing"),
            ("job", "background_processing"),
            ("task", "task_execution"),
            ("queue", "queue_management"),
            ("scheduler", "scheduled_execution"),
        ],
        "model": [
            ("schema", "data_schema"),
            ("entity", "data_entity"),
            ("domain", "domain_model"),
            ("model", "data_model"),
        ],
        "schema": [
            ("schema", "data_schema"),
            ("contract", "data_contract"),
            ("dto", "data_transfer_object"),
            ("payload", "data_payload_definition"),
        ],
        "helper": [
            ("utils", "utility_functions"),
            ("utility", "utility_functions"),
            ("helpers", "helper_functions"),
            ("common", "shared_logic"),
            ("shared", "shared_logic"),
        ],
        "cli": [
            ("command", "cli_command"),
            ("cli", "cli_interface"),
            ("main", "application_entrypoint"),
            ("__main__", "application_entrypoint"),
        ],
        "prompt": [
            ("prompt", "ai_prompt_definition"),
            ("template", "prompt_template"),
            ("instruction", "ai_instruction_definition"),
        ],
        "sql": [
            ("migration", "database_migration"),
            ("query", "database_query"),
            ("view", "database_view"),
            ("table", "database_table_definition"),
            ("schema", "database_schema_definition"),
        ],
        "component": [
            ("component", "ui_component"),
            ("view", "ui_view"),
            ("page", "ui_page"),
            ("layout", "ui_layout"),
        ],
        "documentation": [
            ("readme", "project_documentation"),
            ("docs", "technical_documentation"),
            ("guide", "usage_documentation"),
        ],
    }

    FEATURE_PATTERNS: Dict[str, List[Tuple[str, str]]] = {
        "test": [
            ("test", "testing_infrastructure"),
            ("e2e", "end_to_end_testing"),
            ("integration", "integration_testing"),
            ("unit", "unit_testing"),
        ],
        "config": [
            ("config", "configuration_system"),
            ("settings", "configuration_system"),
            ("env", "environment_management"),
            ("requirements", "dependency_management"),
        ],
        "service": [
            ("manager", "orchestration_layer"),
            ("handler", "request_processing"),
            ("repository", "data_layer"),
            ("database", "persistence_layer"),
            ("db", "persistence_layer"),
            ("auth", "authentication"),
            ("security", "security"),
            ("cache", "caching"),
        ],
        "route": [
            ("api", "api_layer"),
            ("endpoint", "routing_layer"),
            ("router", "routing_layer"),
            ("route", "routing_layer"),
        ],
        "worker": [
            ("job", "background_worker"),
            ("task", "background_worker"),
            ("queue", "task_queue_system"),
            ("scheduler", "scheduling_system"),
        ],
        "model": [
            ("schema", "data_modeling"),
            ("entity", "domain_modeling"),
            ("domain", "domain_modeling"),
        ],
        "schema": [
            ("schema", "data_modeling"),
            ("contract", "contract_definition"),
            ("dto", "data_transfer"),
        ],
        "helper": [
            ("utils", "utility_library"),
            ("helpers", "utility_library"),
            ("common", "shared_components"),
            ("shared", "shared_components"),
        ],
        "cli": [
            ("cli", "cli_interface"),
            ("command", "cli_interface"),
            ("main", "application_startup"),
        ],
        "prompt": [
            ("prompt", "ai_prompting"),
            ("template", "ai_prompting"),
        ],
        "sql": [
            ("migration", "database_migrations"),
            ("query", "database_queries"),
            ("schema", "database_schema"),
        ],
        "component": [
            ("component", "frontend_ui"),
            ("page", "frontend_page"),
            ("view", "frontend_view"),
        ],
    }

    CORE_INDICATORS: List[str] = [
        "core",
        "main",
        "app",
        "base",
        "default",
        "primary",
        "auth",
        "security",
        "cache",
        "session",
        "config",
        "settings",
        "database",
        "db",
        "orm",
        "model",
        "schema",
        "router",
        "route",
        "api",
    ]

    def __init__(self, project_root: str):
        self.project_root = Path(project_root).resolve()

    def classify_files(self, files_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Add semantic labels to all file records.
        """
        semantic_labels: List[Dict[str, Any]] = []

        for file_info in files_data:
            file_id = self._get_file_id(file_info)
            path = self._get_file_path(file_info)
            file_type = str(file_info.get("file_type", "unknown") or "unknown")

            if not file_id or not path:
                continue

            labels = self._analyze_file(path, file_type)

            semantic_labels.append(
                {
                    "file_id": file_id,
                    "path": path,
                    "file_type": file_type,
                    "semantic_labels": labels,
                }
            )

        return semantic_labels

    def _analyze_file(self, path: str, file_type: str) -> Dict[str, Any]:
        """
        Analyze a single file and return semantic labels.
        """
        content = self._read_file_content(path)

        responsibility = self._determine_responsibility(path, file_type, content)
        feature = self._determine_feature(path, file_type, content)
        importance = self._calculate_importance(path, file_type, content)
        is_core = self._is_core_file(path, file_type, content)

        signals = self._build_signals(
            path=path,
            file_type=file_type,
            content=content,
            responsibility=responsibility,
            feature=feature,
            importance=importance,
            is_core=is_core,
        )

        return {
            "responsibility": responsibility,
            "feature": feature,
            "importance": importance,
            "is_core": is_core,
            "signals": signals,
        }

    def _read_file_content(self, path: str) -> str:
        """
        Safely read file content with fallback.
        """
        try:
            normalized = path.replace("\\", "/")
            file_path = Path(normalized)

            if not file_path.is_absolute():
                file_path = self.project_root / normalized

            if file_path.exists() and file_path.is_file():
                return file_path.read_text(encoding="utf-8", errors="ignore")[:10000]
        except Exception:
            pass

        return ""

    def _determine_responsibility(self, path: str, file_type: str, content: str) -> str:
        """
        Determine the primary responsibility of a file.
        """
        path_lower = path.lower()
        content_lower = content.lower()

        for ft_type, patterns in self.RESPONSIBILITY_PATTERNS.items():
            if file_type == ft_type:
                for keyword, responsibility in patterns:
                    if keyword in path_lower:
                        return responsibility

        if "def test_" in content_lower or re.search(r"^\s*assert\s+", content, re.MULTILINE):
            return "test_coverage"

        if "os.getenv" in content_lower or "os.environ" in content_lower:
            return "environment_configuration"

        if re.search(r"\bclass\s+\w*manager\b", content, re.IGNORECASE):
            return "orchestration"

        if re.search(r"\bclass\s+\w*handler\b", content, re.IGNORECASE):
            return "request_handling"

        if re.search(r"\bclass\s+\w*repository\b", content, re.IGNORECASE):
            return "data_access"

        if re.search(r"\bclass\s+\w*service\b", content, re.IGNORECASE):
            return "business_logic"

        default_map = {
            "test": "test_coverage",
            "config": "configuration_management",
            "service": "business_logic",
            "route": "request_routing",
            "worker": "background_processing",
            "model": "data_schema",
            "schema": "data_schema",
            "helper": "utility_functions",
            "cli": "application_entrypoint",
            "prompt": "ai_prompt_definition",
            "sql": "database_logic",
            "component": "ui_component",
            "documentation": "technical_documentation",
        }

        return default_map.get(file_type, "general_purpose")

    def _determine_feature(self, path: str, file_type: str, content: str) -> str:
        """
        Determine which feature area a file belongs to.
        """
        path_lower = path.lower()
        content_lower = content.lower()

        for ft_type, patterns in self.FEATURE_PATTERNS.items():
            if file_type == ft_type:
                for keyword, feature in patterns:
                    if keyword in path_lower:
                        return feature

        if "pytest" in content_lower or "unittest" in content_lower:
            return "testing_infrastructure"

        if "fastapi" in content_lower or "flask" in content_lower or "django" in content_lower:
            return "api_layer"

        if "sqlalchemy" in content_lower or "orm" in content_lower:
            return "data_modeling"

        if "mysql" in content_lower or "postgres" in content_lower or "sqlite" in content_lower:
            return "persistence_layer"

        if "openai" in content_lower or "anthropic" in content_lower or "llm" in content_lower:
            return "ai_integration"

        default_map = {
            "test": "testing_infrastructure",
            "config": "configuration_system",
            "service": "business_logic",
            "route": "api_layer",
            "worker": "background_worker",
            "model": "data_modeling",
            "schema": "data_modeling",
            "helper": "utility_library",
            "cli": "cli_interface",
            "prompt": "ai_prompting",
            "sql": "database_layer",
            "component": "frontend_ui",
            "documentation": "documentation",
        }

        return default_map.get(file_type, "general_purpose")

    def _calculate_importance(self, path: str, file_type: str, content: str) -> float:
        """
        Calculate importance score from 0.0 to 1.0.
        """
        path_score = self._calculate_path_importance(path)
        type_score = self._calculate_type_importance(file_type)
        content_score = self._calculate_content_importance(content)

        score = (path_score * 0.35) + (type_score * 0.25) + (content_score * 0.40)
        return round(min(score, 1.0), 4)

    def _calculate_path_importance(self, path: str) -> float:
        """
        Calculate importance based on path location.
        """
        path_lower = path.replace("\\", "/").lower()

        if path_lower.endswith("__main__.py") or path_lower.endswith("main.py"):
            return 0.95

        core_dirs = ["/core/", "/app/", "/src/", "/api/", "/routes/", "/services/"]
        if any(directory in f"/{path_lower}" for directory in core_dirs):
            return 0.85

        if "/models/" in path_lower or "/schemas/" in path_lower:
            return 0.80

        if "/workers/" in path_lower or "/tasks/" in path_lower or "/jobs/" in path_lower:
            return 0.75

        if "/config/" in path_lower or "/configs/" in path_lower:
            return 0.75

        if "/tests/" in path_lower or "/test_" in path_lower:
            return 0.55

        if "/helpers/" in path_lower or "/utils/" in path_lower:
            return 0.50

        if "/docs/" in path_lower:
            return 0.25

        return 0.35

    def _calculate_type_importance(self, file_type: str) -> float:
        """
        Calculate importance based on file type.
        """
        importance_map = {
            "route": 0.90,
            "service": 0.85,
            "model": 0.80,
            "schema": 0.78,
            "config": 0.75,
            "worker": 0.70,
            "cli": 0.68,
            "sql": 0.65,
            "prompt": 0.60,
            "component": 0.55,
            "test": 0.50,
            "helper": 0.45,
            "documentation": 0.20,
            "style": 0.20,
            "template": 0.30,
            "unknown": 0.30,
        }

        return importance_map.get(file_type, 0.50)

    def _calculate_content_importance(self, content: str) -> float:
        """
        Calculate importance based on lightweight content analysis.
        """
        if not content:
            return 0.20

        score = 0.0
        content_lower = content.lower()

        if "def main" in content_lower or "if __name__ == \"__main__\"" in content_lower:
            score += 0.25

        if "fastapi" in content_lower or "flask" in content_lower or "django" in content_lower:
            score += 0.20

        if "class config" in content_lower or "settings" in content_lower:
            score += 0.15

        if "sqlalchemy" in content_lower or "mysql" in content_lower or "postgres" in content_lower:
            score += 0.15

        class_count = len(re.findall(r"\bclass\s+\w+", content))
        function_count = len(re.findall(r"\bdef\s+\w+", content))
        import_count = len(re.findall(r"^\s*(import|from)\s+", content, re.MULTILINE))

        if class_count >= 3:
            score += 0.20
        elif class_count >= 1:
            score += 0.10

        if function_count >= 10:
            score += 0.20
        elif function_count >= 3:
            score += 0.10

        if import_count >= 8:
            score += 0.15
        elif import_count >= 3:
            score += 0.08

        if chr(34) * 3 in content or chr(39) * 3 in content:
            score += 0.05

        return min(score, 1.0)

    def _is_core_file(self, path: str, file_type: str, content: str) -> bool:
        """
        Determine if a file is likely core to project behavior.
        """
        path_lower = path.lower()

        for indicator in self.CORE_INDICATORS:
            if indicator in path_lower:
                return True

        if file_type in {"route", "service", "config", "model", "schema", "cli"}:
            return True

        core_patterns = [
            r"\bclass\s+(App|Main|Core|Base|Config|Settings)\b",
            r"\bdef\s+(main|initialize|setup|create_app)\b",
            r"\bimport\s+(fastapi|flask|django)\b",
            r"\bfrom\s+(fastapi|flask|django)\b",
        ]

        for pattern in core_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                return True

        return False

    def _build_signals(
        self,
        path: str,
        file_type: str,
        content: str,
        responsibility: str,
        feature: str,
        importance: float,
        is_core: bool,
    ) -> List[Dict[str, Any]]:
        """
        Build explainability signals for downstream AIS-RTS tools.
        """
        path_lower = path.lower()
        content_lower = content.lower()

        signals: List[Dict[str, Any]] = [
            {"signal": "file_type", "value": file_type},
            {"signal": "responsibility", "value": responsibility},
            {"signal": "feature", "value": feature},
            {"signal": "importance", "value": importance},
            {"signal": "is_core", "value": is_core},
        ]

        for indicator in self.CORE_INDICATORS:
            if indicator in path_lower:
                signals.append({"signal": "core_path_indicator", "value": indicator})

        content_checks = [
            ("has_classes", bool(re.search(r"\bclass\s+\w+", content))),
            ("has_functions", bool(re.search(r"\bdef\s+\w+", content))),
            ("uses_environment", "os.getenv" in content_lower or "os.environ" in content_lower),
            ("uses_fastapi", "fastapi" in content_lower),
            (
                "uses_database_terms",
                any(term in content_lower for term in ["sqlalchemy", "mysql", "postgres", "sqlite", "database"]),
            ),
            (
                "uses_ai_terms",
                any(term in content_lower for term in ["openai", "anthropic", "llm", "prompt"]),
            ),
        ]

        for signal_name, present in content_checks:
            if present:
                signals.append({"signal": signal_name, "value": True})

        return signals

    @staticmethod
    def _get_file_id(file_info: Dict[str, Any]) -> Optional[str]:
        """
        Extract file ID from possible metadata shapes.
        """
        value = file_info.get("file_id") or file_info.get("id")
        return str(value) if value else None

    @staticmethod
    def _get_file_path(file_info: Dict[str, Any]) -> Optional[str]:
        """
        Extract file path from possible metadata shapes.
        """
        for key in ("path", "relative_path", "file_path", "absolute_path"):
            value = file_info.get(key)
            if value:
                return str(value).replace("\\", "/")

        return None


def load_json_file(filepath: str) -> List[Dict[str, Any]]:
    """
    Load JSON file and normalize common AIS-RTS wrapper formats.
    """
    input_path = Path(filepath)

    if not input_path.exists():
        raise FileNotFoundError(f"Input JSON file not found: {filepath}")

    with input_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        for key in ("classifications", "files", "files_metadata", "items", "data"):
            value = data.get(key)
            if isinstance(value, list):
                return value

    raise ValueError(
        "Unsupported JSON format. Expected a list or a dict containing one of: "
        "classifications, files, files_metadata, items, data."
    )


def load_symbols_file(filepath: Optional[str]) -> List[Dict[str, Any]]:
    """
    Load optional symbols file. Reserved for future enrichment.
    """
    if not filepath:
        return []

    try:
        return load_json_file(filepath)
    except Exception:
        return []


def resolve_output_path(output_arg: str) -> Path:
    """
    If output is a directory or has no .json suffix, write semantic_labels.json inside it.
    Otherwise write directly to the provided JSON path.
    """
    output_path = Path(output_arg)

    if output_path.suffix.lower() != ".json":
        output_path.mkdir(parents=True, exist_ok=True)
        return output_path / "semantic_labels.json"

    output_path.parent.mkdir(parents=True, exist_ok=True)
    return output_path


def write_json_file(filepath: Path, payload: Dict[str, Any]) -> None:
    """
    Write JSON payload.
    """
    with filepath.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Add semantic labels to files for AIS-RTS."
    )

    parser.add_argument(
        "--project-root",
        default=".",
        help="Root directory of the scanned project. Defaults to current directory.",
    )

    parser.add_argument(
        "--input",
        required=True,
        help="Path to files JSON or file_type_classifications JSON.",
    )

    parser.add_argument(
        "--symbols-input",
        help="Path to symbols JSON. Optional and reserved for future enrichment.",
    )

    parser.add_argument(
        "--output",
        default="data/semantic",
        help="Output directory or JSON output path.",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    files_data = load_json_file(args.input)
    symbols_data = load_symbols_file(args.symbols_input)

    if not files_data:
        print("No files data found. Exiting.")
        return

    classifier = SemanticClassifier(args.project_root)

    print("Starting semantic classification...")
    semantic_labels = classifier.classify_files(files_data)

    output_path = resolve_output_path(args.output)
    payload = {
        "project_root": str(Path(args.project_root).resolve()),
        "input": args.input,
        "symbols_input": args.symbols_input,
        "file_count": len(files_data),
        "semantic_label_count": len(semantic_labels),
        "symbols_count": len(symbols_data),
        "semantic_labels": semantic_labels,
    }

    write_json_file(output_path, payload)

    print(f"Semantic classification complete: {len(semantic_labels)} files labeled.")
    print(f"Output written to: {output_path}")


if __name__ == "__main__":
    main()
