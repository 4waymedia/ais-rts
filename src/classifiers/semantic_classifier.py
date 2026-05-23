# ****************************************************************************************
# File: semantic_classifier.py
# Location: src/classifiers/
# Description: Adds semantic labels to files for AIS-RTS scope intelligence.
#              Produces responsibility, feature area, importance, and core-file signals.
#              Outputs 4 canonical contracts:
#                - data/semantic/responsibilities.json    (§18)
#                - data/semantic/features.json            (§19)
#                - data/semantic/file_semantics.json      (§20)
#                - data/semantic/symbol_semantics.json    (§21)
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
#
# Configuration:
#   - project_root: Root directory of the scanned project.
#   - input: JSON file containing file type classifications (or file metadata).
#   - symbols_input: Optional JSON file containing symbol records.
#   - output_dir: Directory to write semantic outputs.
#
# Dependencies:
#   - Python standard library: argparse, json, re, hashlib, pathlib, typing
#
# Usage:
#   python src/extractors/semantic_classifier.py \
#       --project-root . \
#       --input data/extracted/file_type_classifications.json \
#       --symbols-input data/extracted/symbols.json \
#       --output-dir data/semantic
#
# Notes:
#   - This script is deterministic and rule-based (classification_origin = "rule").
#   - It reads file type classifications and symbol data, and produces 4 canonical outputs.
# ****************************************************************************************

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class SemanticClassifier:
    """
    Adds semantic labels to discovered/classified project files.
    Outputs conform to canonical JSON contracts §18-21.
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

    RESPONSIBILITY_DESCRIPTIONS: Dict[str, str] = {
        "test_coverage": "Contains tests for verifying code behavior.",
        "test_fixture_data": "Provides test fixture data or factories.",
        "test_mocking": "Provides mock objects for test isolation.",
        "end_to_end_test_coverage": "Contains end-to-end tests.",
        "integration_test_coverage": "Contains integration tests.",
        "unit_test_coverage": "Contains unit tests.",
        "configuration_management": "Manages application configuration.",
        "settings_management": "Manages application settings.",
        "environment_configuration": "Manages environment variables and configuration.",
        "constant_definitions": "Defines application constants.",
        "dependency_configuration": "Manages project dependencies.",
        "project_configuration": "Defines project-level configuration.",
        "orchestration": "Orchestrates complex workflows across components.",
        "request_handling": "Handles incoming requests and dispatches them.",
        "business_logic": "Contains core business logic and rules.",
        "data_access": "Provides data access and persistence operations.",
        "data_persistence": "Handles database persistence operations.",
        "external_service_client": "Client for communicating with external services.",
        "api_gateway": "API gateway for external service routing.",
        "endpoint_routing": "Routes requests to appropriate handlers.",
        "request_routing": "Routes incoming requests to handlers.",
        "background_processing": "Processes tasks in the background.",
        "task_execution": "Executes scheduled or queued tasks.",
        "queue_management": "Manages task queues and job scheduling.",
        "scheduled_execution": "Handles scheduled task execution.",
        "data_schema": "Defines data schemas and structures.",
        "data_entity": "Defines data entities for the domain.",
        "domain_model": "Defines domain models and business objects.",
        "data_model": "Defines data models for persistence.",
        "data_contract": "Defines data contracts between components.",
        "data_transfer_object": "Defines data transfer objects (DTOs).",
        "data_payload_definition": "Defines API payload structures.",
        "utility_functions": "Provides utility functions used across the project.",
        "helper_functions": "Provides helper functions for common operations.",
        "shared_logic": "Contains logic shared across multiple components.",
        "cli_command": "Defines CLI commands and argument parsing.",
        "cli_interface": "Provides the CLI interface for the application.",
        "application_entrypoint": "Main entrypoint for application startup.",
        "ai_prompt_definition": "Defines AI prompt templates and instructions.",
        "prompt_template": "Provides prompt templates for AI interactions.",
        "ai_instruction_definition": "Defines instructions for AI behavior.",
        "database_migration": "Manages database schema migrations.",
        "database_query": "Contains database query definitions.",
        "database_view": "Defines database views.",
        "database_table_definition": "Defines database table schemas.",
        "database_schema_definition": "Defines database schema structure.",
        "ui_component": "Defines a reusable UI component.",
        "ui_view": "Defines a UI view or page.",
        "ui_page": "Defines a page-level UI component.",
        "ui_layout": "Defines a UI layout structure.",
        "project_documentation": "Top-level project documentation.",
        "technical_documentation": "Technical documentation for the codebase.",
        "usage_documentation": "Usage guides and how-to documentation.",
    }

    RESPONSIBILITY_SLUGS: Dict[str, str] = {
        "test_coverage": "test_coverage",
        "test_fixture_data": "test_fixture_data",
        "test_mocking": "test_mocking",
        "end_to_end_test_coverage": "end_to_end_test_coverage",
        "integration_test_coverage": "integration_test_coverage",
        "unit_test_coverage": "unit_test_coverage",
        "configuration_management": "configuration_management",
        "settings_management": "settings_management",
        "environment_configuration": "environment_configuration",
        "constant_definitions": "constant_definitions",
        "dependency_configuration": "dependency_configuration",
        "project_configuration": "project_configuration",
        "orchestration": "orchestration",
        "request_handling": "request_handling",
        "business_logic": "business_logic",
        "data_access": "data_access",
        "data_persistence": "data_persistence",
        "external_service_client": "external_service_client",
        "api_gateway": "api_gateway",
        "endpoint_routing": "endpoint_routing",
        "request_routing": "request_routing",
        "background_processing": "background_processing",
        "task_execution": "task_execution",
        "queue_management": "queue_management",
        "scheduled_execution": "scheduled_execution",
        "data_schema": "data_schema",
        "data_entity": "data_entity",
        "domain_model": "domain_model",
        "data_model": "data_model",
        "data_contract": "data_contract",
        "data_transfer_object": "data_transfer_object",
        "data_payload_definition": "data_payload_definition",
        "utility_functions": "utility_functions",
        "helper_functions": "helper_functions",
        "shared_logic": "shared_logic",
        "cli_command": "cli_command",
        "cli_interface": "cli_interface",
        "application_entrypoint": "application_entrypoint",
        "ai_prompt_definition": "ai_prompt_definition",
        "prompt_template": "prompt_template",
        "ai_instruction_definition": "ai_instruction_definition",
        "database_migration": "database_migration",
        "database_query": "database_query",
        "database_view": "database_view",
        "database_table_definition": "database_table_definition",
        "database_schema_definition": "database_schema_definition",
        "ui_component": "ui_component",
        "ui_view": "ui_view",
        "ui_page": "ui_page",
        "ui_layout": "ui_layout",
        "project_documentation": "project_documentation",
        "technical_documentation": "technical_documentation",
        "usage_documentation": "usage_documentation",
        "general_purpose": "general_purpose",
        "database_logic": "database_logic",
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

    FEATURE_DESCRIPTIONS: Dict[str, str] = {
        "testing_infrastructure": "Testing infrastructure for verifying code behavior.",
        "end_to_end_testing": "End-to-end testing of complete workflows.",
        "integration_testing": "Integration testing between components.",
        "unit_testing": "Unit testing of individual code units.",
        "configuration_system": "Application configuration management system.",
        "environment_management": "Environment variable and configuration management.",
        "dependency_management": "Project dependency management and tracking.",
        "orchestration_layer": "Orchestration of complex multi-step workflows.",
        "request_processing": "Processing and routing of incoming requests.",
        "data_layer": "Data access and persistence layer.",
        "persistence_layer": "Database persistence and storage layer.",
        "authentication": "Authentication and authorization system.",
        "security": "Security-related functionality.",
        "caching": "Caching system for performance optimization.",
        "api_layer": "API layer for external communication.",
        "routing_layer": "Request routing and endpoint management.",
        "background_worker": "Background worker for asynchronous processing.",
        "task_queue_system": "Task queue management and job scheduling.",
        "scheduling_system": "Scheduled task execution system.",
        "data_modeling": "Data modeling and schema definition.",
        "domain_modeling": "Domain modeling of business concepts.",
        "contract_definition": "Data contract definition between systems.",
        "data_transfer": "Data transfer object definitions.",
        "utility_library": "Utility functions shared across the project.",
        "shared_components": "Components shared across multiple features.",
        "cli_interface": "Command-line interface for the application.",
        "application_startup": "Application startup and initialization.",
        "ai_prompting": "AI prompt engineering and template management.",
        "database_migrations": "Database schema migration management.",
        "database_queries": "Database query definitions and optimization.",
        "database_schema": "Database schema structure and design.",
        "frontend_ui": "Frontend UI components and views.",
        "frontend_page": "Frontend page-level components.",
        "frontend_view": "Frontend view components.",
        "business_logic": "Core business logic implementation.",
        "utility_library": "Utility functions shared across the project.",
        "general_purpose": "General purpose functionality.",
        "documentation": "Project documentation and guides.",
        "database_layer": "Database interaction and query layer.",
    }

    FEATURE_SLUGS: Dict[str, str] = {
        "testing_infrastructure": "testing_infrastructure",
        "end_to_end_testing": "end_to_end_testing",
        "integration_testing": "integration_testing",
        "unit_testing": "unit_testing",
        "configuration_system": "configuration_system",
        "environment_management": "environment_management",
        "dependency_management": "dependency_management",
        "orchestration_layer": "orchestration_layer",
        "request_processing": "request_processing",
        "data_layer": "data_layer",
        "persistence_layer": "persistence_layer",
        "authentication": "authentication",
        "security": "security",
        "caching": "caching",
        "api_layer": "api_layer",
        "routing_layer": "routing_layer",
        "background_worker": "background_worker",
        "task_queue_system": "task_queue_system",
        "scheduling_system": "scheduling_system",
        "data_modeling": "data_modeling",
        "domain_modeling": "domain_modeling",
        "contract_definition": "contract_definition",
        "data_transfer": "data_transfer",
        "utility_library": "utility_library",
        "shared_components": "shared_components",
        "cli_interface": "cli_interface",
        "application_startup": "application_startup",
        "ai_prompting": "ai_prompting",
        "database_migrations": "database_migrations",
        "database_queries": "database_queries",
        "database_schema": "database_schema",
        "frontend_ui": "frontend_ui",
        "frontend_page": "frontend_page",
        "frontend_view": "frontend_view",
        "business_logic": "business_logic",
        "general_purpose": "general_purpose",
        "documentation": "documentation",
        "database_layer": "database_layer",
    }

    CORE_INDICATORS: List[str] = [
        "core", "main", "app", "base", "default", "primary",
        "auth", "security", "cache", "session",
        "config", "settings", "database", "db", "orm",
        "model", "schema", "router", "route", "api",
    ]

    def __init__(self, project_root: str, project_id: str = "unknown"):
        self.project_root = Path(project_root).resolve()
        self.project_id = project_id

    def classify(self, files_data: List[Dict[str, Any]], symbols_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Run full semantic classification and return records for all 4 canonical outputs.

        Returns:
            {
                "responsibilities": [...],  # §18
                "features": [...],          # §19
                "file_semantics": [...],    # §20
                "symbol_semantics": [...],  # §21
            }
        """
        # Collect unique responsibility and feature names across all files
        responsibility_names: Dict[str, int] = {}  # name -> count
        feature_names: Dict[str, int] = {}          # name -> count

        file_semantics = []
        for file_info in files_data:
            file_id = self._get_file_id(file_info)
            path = self._get_file_path(file_info)
            file_type = str(file_info.get("file_type", "unknown") or "unknown")

            if not file_id or not path:
                continue

            content = self._read_file_content(path)
            labels = self._analyze_file(path, file_type, content)

            resp_name = labels["responsibility"]
            feat_name = labels["feature"]

            responsibility_names[resp_name] = responsibility_names.get(resp_name, 0) + 1
            feature_names[feat_name] = feature_names.get(feat_name, 0) + 1

            file_semantics.append({
                "file_semantic_id": self._make_semantic_id("filesem", file_id),
                "project_id": self.project_id,
                "file_id": file_id,
                "responsibility_ids": [self._make_responsibility_id(resp_name)],
                "feature_ids": [self._make_feature_id(feat_name)],
                "summary": self._generate_summary(path, file_type, resp_name),
                "importance_score": labels["importance"],
                "is_core_file": labels["is_core"],
                "classification_origin": "rule",
            })

        responsibilities = [
            {
                "responsibility_id": self._make_responsibility_id(name),
                "project_id": self.project_id,
                "name": name,
                "description": self.RESPONSIBILITY_DESCRIPTIONS.get(name, f"Responsibility for {name}."),
            }
            for name in sorted(responsibility_names.keys())
        ]

        features = [
            {
                "feature_id": self._make_feature_id(name),
                "project_id": self.project_id,
                "name": name.replace("_", " ").title(),
                "slug": name,
                "category": self._infer_feature_category(name),
                "description": self.FEATURE_DESCRIPTIONS.get(name, f"Feature area for {name}."),
            }
            for name in sorted(feature_names.keys())
        ]

        # Symbol semantics
        symbol_semantics = []
        for symbol in symbols_data:
            symbol_id = symbol.get("symbol_id")
            if not symbol_id:
                continue

            file_path = symbol.get("file_path") or symbol.get("file") or ""
            qual_name = symbol.get("qualified_name", "")
            symbol_type = symbol.get("symbol_type", "unknown")

            resp_name = self._infer_symbol_responsibility(qual_name, symbol_type)
            feat_name = self._infer_symbol_feature(qual_name, symbol_type)

            # Ensure these names are also registered
            if resp_name not in responsibility_names:
                responsibility_names[resp_name] = 0
            if feat_name not in feature_names:
                feature_names[feat_name] = 0

            summary = symbol.get("docstring_summary") or f"{symbol_type.capitalize()} {symbol.get('name', 'unknown')}."

            symbol_semantics.append({
                "symbol_semantic_id": self._make_semantic_id("symsem", symbol_id),
                "project_id": self.project_id,
                "symbol_id": symbol_id,
                "responsibility_ids": [self._make_responsibility_id(resp_name)],
                "feature_ids": [self._make_feature_id(feat_name)],
                "summary": summary,
                "importance_score": self._calculate_symbol_importance(symbol_type),
                "classification_origin": "rule",
            })

        return {
            "responsibilities": responsibilities,
            "features": features,
            "file_semantics": file_semantics,
            "symbol_semantics": symbol_semantics,
        }

    def _make_responsibility_id(self, name: str) -> str:
        slug = self.RESPONSIBILITY_SLUGS.get(name, name.replace(" ", "_").lower())
        return f"resp_{slug}"

    def _make_feature_id(self, name: str) -> str:
        slug = self.FEATURE_SLUGS.get(name, name.replace(" ", "_").lower())
        return f"feat_{slug}"

    def _make_semantic_id(self, prefix: str, source_id: str) -> str:
        raw = f"{prefix}:{source_id}"
        return f"{prefix}_{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12]}"

    def _infer_feature_category(self, feature_name: str) -> str:
        category_map: Dict[str, str] = {
            "test": "testing",
            "testing": "testing",
            "config": "configuration",
            "configuration": "configuration",
            "environment": "configuration",
            "dependency": "configuration",
            "api": "api",
            "routing": "api",
            "data": "data_management",
            "model": "data_management",
            "persistence": "data_management",
            "database": "data_management",
            "frontend": "frontend",
            "ui": "frontend",
            "cli": "cli",
            "ai": "ai",
            "prompt": "ai",
            "auth": "security",
            "security": "security",
            "background": "background_processing",
            "worker": "background_processing",
            "queue": "background_processing",
            "scheduling": "background_processing",
            "business": "business_logic",
            "orchestration": "business_logic",
            "documentation": "documentation",
            "general": "general",
        }
        for key, category in category_map.items():
            if key in feature_name:
                return category
        return "general"

    def _analyze_file(self, path: str, file_type: str, content: str) -> Dict[str, Any]:
        """
        Analyze a single file and return semantic labels.
        """
        responsibility = self._determine_responsibility(path, file_type, content)
        feature = self._determine_feature(path, file_type, content)
        importance = self._calculate_importance(path, file_type, content)
        is_core = self._is_core_file(path, file_type, content)

        return {
            "responsibility": responsibility,
            "feature": feature,
            "importance": importance,
            "is_core": is_core,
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

    def _infer_symbol_responsibility(self, qual_name: str, symbol_type: str) -> str:
        """
        Infer a responsibility label for a symbol based on its name and type.
        """
        name_lower = qual_name.lower()

        if symbol_type == "class":
            if "manager" in name_lower:
                return "orchestration"
            if "handler" in name_lower:
                return "request_handling"
            if "repository" in name_lower or "store" in name_lower:
                return "data_access"
            if "service" in name_lower:
                return "business_logic"
            if "controller" in name_lower:
                return "business_logic"
            if "config" in name_lower or "settings" in name_lower:
                return "configuration_management"
            if "schema" in name_lower or "model" in name_lower or "entity" in name_lower:
                return "data_schema"
            if "worker" in name_lower or "job" in name_lower or "task" in name_lower:
                return "background_processing"
            if "command" in name_lower or "cli" in name_lower:
                return "cli_command"
            if "router" in name_lower or "route" in name_lower or "endpoint" in name_lower:
                return "request_routing"
            return "business_logic"

        if symbol_type == "function":
            if "main" in name_lower:
                return "application_entrypoint"
            if "test_" in name_lower or "_test" in name_lower:
                return "test_coverage"
            if "get_" in name_lower or "set_" in name_lower:
                return "utility_functions"
            if "handle" in name_lower or "process" in name_lower:
                return "request_handling"
            if "load" in name_lower or "read" in name_lower or "fetch" in name_lower:
                return "data_access"
            return "utility_functions"

        if symbol_type == "constant":
            return "constant_definitions"

        return "general_purpose"

    def _infer_symbol_feature(self, qual_name: str, symbol_type: str) -> str:
        """
        Infer a feature area for a symbol based on its name and type.
        """
        name_lower = qual_name.lower()

        if symbol_type == "class":
            if "manager" in name_lower or "orchestrator" in name_lower:
                return "orchestration_layer"
            if "repository" in name_lower or "store" in name_lower or "database" in name_lower:
                return "data_layer"
            if "service" in name_lower:
                return "business_logic"
            if "controller" in name_lower:
                return "request_processing"
            if "config" in name_lower:
                return "configuration_system"
            if "schema" in name_lower or "model" in name_lower:
                return "data_modeling"
            if "worker" in name_lower or "task" in name_lower:
                return "background_worker"
            if "command" in name_lower:
                return "cli_interface"
            if "router" in name_lower or "route" in name_lower:
                return "routing_layer"
            if "handler" in name_lower:
                return "request_processing"
            return "business_logic"

        if symbol_type == "function":
            if "main" in name_lower:
                return "application_startup"
            if "test_" in name_lower:
                return "testing_infrastructure"
            return "utility_library"

        return "general_purpose"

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
            "route": 0.90, "service": 0.85, "model": 0.80,
            "schema": 0.78, "config": 0.75, "worker": 0.70,
            "cli": 0.68, "sql": 0.65, "prompt": 0.60,
            "component": 0.55, "test": 0.50, "helper": 0.45,
            "documentation": 0.20, "style": 0.20, "template": 0.30,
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

        if "def main" in content_lower or 'if __name__ == "__main__"' in content_lower:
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

    def _calculate_symbol_importance(self, symbol_type: str) -> float:
        """
        Calculate importance score for a symbol based on its type.
        """
        importance_map = {
            "class": 0.80,
            "function": 0.65,
            "method": 0.60,
            "constant": 0.40,
            "route_handler": 0.90,
            "task_runner": 0.85,
        }
        return importance_map.get(symbol_type, 0.50)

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

    def _generate_summary(self, path: str, file_type: str, responsibility: str) -> str:
        """
        Generate a short summary for a file based on its type and detected responsibility.
        """
        name = Path(path).stem

        summary_parts = {
            "test": f"Tests for verifying code behavior in {name}.",
            "route": f"API route definitions for {name}.",
            "cli": f"CLI command definitions for {name}.",
            "worker": f"Background worker/job definitions for {name}.",
            "service": f"Service layer for {name} business logic.",
            "config": f"Configuration definitions for {name}.",
            "model": f"Data model definitions for {name}.",
            "schema": f"Schema definitions for {name}.",
            "helper": f"Utility and helper functions for {name}.",
            "sql": f"SQL/database definitions for {name}.",
            "prompt": f"AI prompt definitions for {name}.",
            "component": f"Component definitions for {name}.",
            "documentation": f"Documentation for {name}.",
        }

        base = summary_parts.get(file_type, f"{file_type.capitalize()} file for {name}.")
        return f"{base} Responsibility: {responsibility.replace('_', ' ')}."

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
        for key in ("classifications", "files", "files_metadata", "items", "data", "symbols"):
            value = data.get(key)
            if isinstance(value, list):
                return value

    raise ValueError(
        "Unsupported JSON format. Expected a list or a dict containing one of: "
        "classifications, files, files_metadata, items, data, symbols."
    )


def load_symbols_file(filepath: Optional[str]) -> List[Dict[str, Any]]:
    """
    Load optional symbols file.
    """
    if not filepath:
        return []

    try:
        return load_json_file(filepath)
    except Exception:
        return []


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
        help="Path to file type classifications JSON or file metadata JSON.",
    )

    parser.add_argument(
        "--symbols-input",
        help="Path to symbols JSON. Optional for generating symbol semantics.",
    )

    parser.add_argument(
        "--output-dir",
        default="data/semantic",
        help="Output directory for semantic JSON files.",
    )

    return parser.parse_args()


def write_json_file(filepath: Path, payload: Any) -> None:
    """
    Write JSON payload.
    """
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with filepath.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def main() -> None:
    args = parse_args()

    files_data = load_json_file(args.input)
    symbols_data = load_symbols_file(args.symbols_input)

    if not files_data:
        print("No files data found. Exiting.")
        return

    # Load project manifest for project_id
    project_id = "unknown"
    manifest_path = Path(args.project_root) / "data" / "extracted" / "project_manifest.json"
    if manifest_path.exists():
        try:
            with manifest_path.open("r", encoding="utf-8") as f:
                manifest = json.load(f)
            project_id = manifest.get("project_id", manifest.get("project_name", "unknown"))
        except Exception as e:
            print(f"Warning: Could not read manifest: {e}")

    classifier = SemanticClassifier(args.project_root, project_id=project_id)

    print("Starting semantic classification...")
    print(f"  Files: {len(files_data)}")
    print(f"  Symbols: {len(symbols_data)}")

    result = classifier.classify(files_data, symbols_data)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Write responsibilities.json (§18)
    write_json_file(output_dir / "responsibilities.json", result["responsibilities"])
    print(f"  Responsibilities: {len(result['responsibilities'])} → {output_dir / 'responsibilities.json'}")

    # Write features.json (§19)
    write_json_file(output_dir / "features.json", result["features"])
    print(f"  Features: {len(result['features'])} → {output_dir / 'features.json'}")

    # Write file_semantics.json (§20)
    write_json_file(output_dir / "file_semantics.json", result["file_semantics"])
    print(f"  File semantics: {len(result['file_semantics'])} → {output_dir / 'file_semantics.json'}")

    # Write symbol_semantics.json (§21)
    write_json_file(output_dir / "symbol_semantics.json", result["symbol_semantics"])
    print(f"  Symbol semantics: {len(result['symbol_semantics'])} → {output_dir / 'symbol_semantics.json'}")

    print("Semantic classification complete.")


if __name__ == "__main__":
    main()