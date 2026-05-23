# ****************************************************************************************
# File: file_classifier.py
# Location: extractors/
# Description: Classifies files into types (service, route, config, etc.) based on path and name rules.
#              Designed for AIS-RTS scope intelligence.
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
#   - Python standard library: argparse, re, hashlib, json, pathlib, typing
#
# Usage:
#   python3 extractors/file_classifier.py \
#       --project-root /path/to/project \
#       --input files_metadata.json \
#       --output file_type_classifications.json
#
# Notes:
#   - Uses deterministic path and naming rules for file type classification.
#   - Follows the rules defined in V1 entities and relationships documentation.
#   - Produces file_type_classifications.json.
# ****************************************************************************************

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class FileClassifier:
    """
    Classifies files into AIS-RTS file types using deterministic path, name,
    and extension rules.

    Expected files_metadata item shape:

        {
            "file_id": "optional-existing-id",
            "path": "relative/or/absolute/path/to/file.py",
            "extension": ".py"
        }

    Output item shape:

        {
            "classification_id": "...",
            "file_id": "...",
            "path": "...",
            "extension": ".py",
            "file_type": "service",
            "confidence": 0.95,
            "matched_rule": "...",
            "matched_rule_type": "path",
            "signals": [...]
        }
    """

    DEFAULT_FILE_TYPE = "unknown"

    def __init__(self, project_root: str, files_metadata: List[Dict[str, Any]]):
        self.project_root = Path(project_root).resolve()
        self.files_metadata = files_metadata

        # Higher rules win because they are evaluated in order.
        # Keep specific rules before general rules.
        self.classification_rules: List[Tuple[str, str, str, float]] = [
            # Tests
            (r"(^|.*/)tests?/.*\.py$", "test", "path", 0.98),
            (r"(^|.*/)test_.*\.py$", "test", "path", 0.98),
            (r".*_test\.py$", "test", "name", 0.98),
            (r"(^|.*/)fixtures?/.*\.py$", "test", "path", 0.95),
            (r"(^|.*/)mocks?/.*\.py$", "test", "path", 0.95),
            (r"(^|.*/)e2e/.*\.py$", "test", "path", 0.95),
            (r"(^|.*/)integration/.*\.py$", "test", "path", 0.95),
            (r"(^|.*/)unit/.*\.py$", "test", "path", 0.95),

            # Routes / API endpoints
            (r"(^|.*/)routes?/.*\.py$", "route", "path", 0.98),
            (r"(^|.*/)routers?/.*\.py$", "route", "path", 0.98),
            (r"(^|.*/)endpoints?/.*\.py$", "route", "path", 0.97),
            (r".*(^|/)api_.*\.py$", "route", "name", 0.90),
            (r".*(_routes?|_router|_endpoint)\.py$", "route", "name", 0.92),

            # CLI / command files
            (r"(^|.*/)cli/.*\.py$", "cli", "path", 0.98),
            (r"(^|.*/)bin/.*\.py$", "cli", "path", 0.95),
            (r"(^|.*/)commands?/.*\.py$", "cli", "path", 0.95),
            (r"(^|.*/)__main__\.py$", "cli", "path", 0.95),
            (r"(^|.*/)main\.py$", "cli", "path", 0.80),
            (r".*(_cli|_command)\.py$", "cli", "name", 0.92),

            # Workers / jobs / tasks
            (r"(^|.*/)workers?/.*\.py$", "worker", "path", 0.98),
            (r"(^|.*/)jobs?/.*\.py$", "worker", "path", 0.96),
            (r"(^|.*/)tasks?/.*\.py$", "worker", "path", 0.95),
            (r"(^|.*/)queues?/.*\.py$", "worker", "path", 0.92),
            (r".*(_worker|_job|_task|_queue)\.py$", "worker", "name", 0.92),

            # Models / schemas / contracts
            (r"(^|.*/)models?/.*\.py$", "model", "path", 0.97),
            (r".*(_model|models)\.py$", "model", "name", 0.90),
            (r"(^|.*/)schemas?/.*\.py$", "schema", "path", 0.97),
            (r"(^|.*/)contracts?/.*\.py$", "schema", "path", 0.95),
            (r".*(_schema|_contract|schemas)\.py$", "schema", "name", 0.90),

            # Config
            (r"(^|.*/)(config|settings|conf|constants|env|environment).*\.py$", "config", "name", 0.98),
            (r".*/config/.*", "config", "path", 0.95),
            (r".*/configs/.*", "config", "path", 0.95),
            (r".*\.(json|yaml|yml|toml|ini|cfg|conf|env)$", "config", "extension", 0.82),
            (r"(^|.*/)\.env(\..*)?$", "config", "name", 0.98),
            (r"(^|.*/)pyproject\.toml$", "config", "name", 0.95),
            (r"(^|.*/)requirements.*\.txt$", "config", "name", 0.90),
            (r"(^|.*/)setup\.py$", "config", "name", 0.85),

            # SQL / database
            (r"(^|.*/)sql/.*\.(sql|py)$", "sql", "path", 0.98),
            (r"(^|.*/)migrations?/.*\.sql$", "sql", "path", 0.98),
            (r"(^|.*/)queries?/.*\.sql$", "sql", "path", 0.98),
            (r"(^|.*/)views?/.*\.sql$", "sql", "path", 0.96),
            (r"(^|.*/)tables?/.*\.sql$", "sql", "path", 0.96),
            (r"(^|.*/)databases?/.*\.sql$", "sql", "path", 0.96),
            (r"(^|.*/)db/.*\.sql$", "sql", "path", 0.96),
            (r"(^|.*/)database/.*\.sql$", "sql", "path", 0.96),
            (r".*\.sql$", "sql", "extension", 0.95),

            # Prompts / AI templates
            (r"(^|.*/)prompts?/.*", "prompt", "path", 0.98),
            (r"(^|.*/)prompt_templates?/.*", "prompt", "path", 0.98),
            (r"(^|.*/)templates?/.*prompt.*", "prompt", "path", 0.92),
            (r".*(prompt|_prompt|prompt_).*\.py$", "prompt", "name", 0.92),
            (r".*(prompt|_prompt|prompt_).*\.(json|yaml|yml|md|txt)$", "prompt", "name", 0.90),

            # Components
            (r"(^|.*/)components?/.*\.py$", "component", "path", 0.92),
            (r".*(_component|component)\.py$", "component", "name", 0.88),

            # Helpers / utilities
            (r"(^|.*/)helpers?/.*\.py$", "helper", "path", 0.95),
            (r"(^|.*/)utils?/.*\.py$", "helper", "path", 0.95),
            (r"(^|.*/)utilities?/.*\.py$", "helper", "path", 0.95),
            (r"(^|.*/)scripts?/.*\.py$", "helper", "path", 0.85),
            (r"(^|.*/)examples?/.*\.py$", "helper", "path", 0.80),
            (r"(^|.*/)docs?/.*\.py$", "helper", "path", 0.75),
            (r".*(utils?|helpers?|common|shared)\.py$", "helper", "name", 0.90),

            # Services / managers / controllers
            (r"(^|.*/)services?/.*\.py$", "service", "path", 0.96),
            (r"(^|.*/)controllers?/.*\.py$", "service", "path", 0.94),
            (r"(^|.*/)managers?/.*\.py$", "service", "path", 0.94),
            (r"(^|.*/)handlers?/.*\.py$", "service", "path", 0.92),
            (r"(^|.*/)core/.*\.py$", "service", "path", 0.84),
            (r"(^|.*/)api/.*\.py$", "service", "path", 0.82),
            (r"(^|.*/)web/.*\.py$", "service", "path", 0.80),
            (r"(^|.*/)app/.*\.py$", "service", "path", 0.78),
            (r".*(service|manager|controller|handler)\.py$", "service", "name", 0.90),
            (r".*(database|db|repository|repo|store)\.py$", "service", "name", 0.88),

            # Documentation
            (r".*\.(md|rst|txt)$", "documentation", "extension", 0.78),

            # Frontend-ish assets, useful if AIS-RTS scans mixed repos
            (r".*\.(tsx|jsx)$", "component", "extension", 0.82),
            (r".*\.(ts|js)$", "service", "extension", 0.68),
            (r".*\.(css|scss|sass|less)$", "style", "extension", 0.90),
            (r".*\.(html|htm)$", "template", "extension", 0.90),
        ]

        self.compiled_rules = [
            (re.compile(pattern, re.IGNORECASE), file_type, rule_type, confidence, pattern)
            for pattern, file_type, rule_type, confidence in self.classification_rules
        ]

    def classify_all(self) -> List[Dict[str, Any]]:
        """
        Classify all files in files_metadata.
        """
        classifications = []

        for file_metadata in self.files_metadata:
            classifications.append(self.classify_file(file_metadata))

        return classifications

    def classify_file(self, file_metadata: Dict[str, Any]) -> Dict[str, Any]:
        """
        Classify one file metadata record.
        """
        raw_path = self._get_file_path(file_metadata)
        normalized_path = self._normalize_path(raw_path)
        extension = self._get_extension(file_metadata, normalized_path)
        file_id = self._get_file_id(file_metadata, normalized_path)

        match = self._match_rule(normalized_path)

        if match:
            file_type = match["file_type"]
            confidence = match["confidence"]
            matched_rule = match["pattern"]
            matched_rule_type = match["rule_type"]
        else:
            file_type = self._fallback_classification(extension)
            confidence = 0.45 if file_type != self.DEFAULT_FILE_TYPE else 0.20
            matched_rule = None
            matched_rule_type = "fallback"

        signals = self._build_signals(
            normalized_path=normalized_path,
            extension=extension,
            file_type=file_type,
            matched_rule=matched_rule,
            matched_rule_type=matched_rule_type,
        )

        classification_id = self._stable_id(
            "file_type_classification",
            file_id,
            normalized_path,
            file_type,
        )

        return {
            "classification_id": classification_id,
            "file_id": file_id,
            "path": normalized_path,
            "extension": extension,
            "file_type": file_type,
            "confidence": confidence,
            "matched_rule": matched_rule,
            "matched_rule_type": matched_rule_type,
            "signals": signals,
        }

    def write_output(self, output_path: str, classifications: Optional[List[Dict[str, Any]]] = None) -> None:
        """
        Write classification results to a JSON file.
        """
        if classifications is None:
            classifications = self.classify_all()

        output = {
            "project_root": str(self.project_root),
            "classification_count": len(classifications),
            "classifications": classifications,
        }

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with output_file.open("w", encoding="utf-8") as f:
            json.dump(output, f, indent=2, ensure_ascii=False)

    def _match_rule(self, normalized_path: str) -> Optional[Dict[str, Any]]:
        """
        Return the first matching classification rule.
        """
        for compiled, file_type, rule_type, confidence, pattern in self.compiled_rules:
            if compiled.match(normalized_path):
                return {
                    "file_type": file_type,
                    "rule_type": rule_type,
                    "confidence": confidence,
                    "pattern": pattern,
                }

        return None

    def _fallback_classification(self, extension: str) -> str:
        """
        Extension-based fallback when no explicit path/name rule matches.
        """
        extension = extension.lower()

        fallback_map = {
            ".py": "service",
            ".sql": "sql",
            ".json": "config",
            ".yaml": "config",
            ".yml": "config",
            ".toml": "config",
            ".ini": "config",
            ".cfg": "config",
            ".conf": "config",
            ".env": "config",
            ".md": "documentation",
            ".rst": "documentation",
            ".txt": "documentation",
            ".html": "template",
            ".htm": "template",
            ".css": "style",
            ".scss": "style",
            ".sass": "style",
            ".less": "style",
            ".js": "service",
            ".ts": "service",
            ".jsx": "component",
            ".tsx": "component",
        }

        return fallback_map.get(extension, self.DEFAULT_FILE_TYPE)

    def _build_signals(
        self,
        normalized_path: str,
        extension: str,
        file_type: str,
        matched_rule: Optional[str],
        matched_rule_type: str,
    ) -> List[Dict[str, Any]]:
        """
        Build a small explainability payload for AIS-RTS inspection/debugging.
        """
        path_obj = Path(normalized_path)
        name = path_obj.name.lower()
        parts = [part.lower() for part in path_obj.parts]

        signals: List[Dict[str, Any]] = [
            {
                "signal": "extension",
                "value": extension,
            },
            {
                "signal": "filename",
                "value": name,
            },
            {
                "signal": "classified_as",
                "value": file_type,
            },
        ]

        if matched_rule:
            signals.append(
                {
                    "signal": "matched_rule",
                    "value": matched_rule,
                    "rule_type": matched_rule_type,
                }
            )

        directory_keywords = [
            "routes",
            "route",
            "api",
            "workers",
            "worker",
            "services",
            "service",
            "models",
            "schemas",
            "config",
            "configs",
            "tests",
            "test",
            "utils",
            "helpers",
            "cli",
            "commands",
            "sql",
            "prompts",
            "templates",
        ]

        for keyword in directory_keywords:
            if keyword in parts:
                signals.append(
                    {
                        "signal": "directory_keyword",
                        "value": keyword,
                    }
                )

        return signals

    def _get_file_path(self, file_metadata: Dict[str, Any]) -> str:
        """
        Extract the best available path field from file metadata.
        """
        for key in ("path", "relative_path", "file_path", "absolute_path"):
            value = file_metadata.get(key)
            if value:
                return str(value)

        raise ValueError(f"File metadata is missing path field: {file_metadata}")

    def _normalize_path(self, raw_path: str) -> str:
        """
        Normalize path to a stable forward-slash relative path where possible.
        """
        path = Path(raw_path)

        if path.is_absolute():
            try:
                path = path.resolve().relative_to(self.project_root)
            except ValueError:
                path = path.resolve()

        normalized = str(path).replace("\\", "/")

        # Remove leading "./" for stable matching/output.
        if normalized.startswith("./"):
            normalized = normalized[2:]

        return normalized

    def _get_extension(self, file_metadata: Dict[str, Any], normalized_path: str) -> str:
        """
        Extract extension from metadata or path.
        """
        extension = file_metadata.get("extension")

        if extension:
            extension = str(extension).lower()
            if extension and not extension.startswith("."):
                extension = f".{extension}"
            return extension

        path = Path(normalized_path)
        return path.suffix.lower()

    def _get_file_id(self, file_metadata: Dict[str, Any], normalized_path: str) -> str:
        """
        Use existing file_id when provided; otherwise generate stable ID from path.
        """
        existing_file_id = file_metadata.get("file_id") or file_metadata.get("id")

        if existing_file_id:
            return str(existing_file_id)

        return self._stable_id("file", normalized_path)

    @staticmethod
    def _stable_id(*parts: str) -> str:
        """
        Generate deterministic hash ID from input parts.
        """
        joined = "::".join(str(part) for part in parts)
        digest = hashlib.sha256(joined.encode("utf-8")).hexdigest()[:16]
        return digest


def load_files_metadata(input_path: str) -> List[Dict[str, Any]]:
    """
    Load file discovery metadata.

    Supports either:

        [
          {"path": "main.py"}
        ]

    or:

        {
          "files": [
            {"path": "main.py"}
          ]
        }
    """
    input_file = Path(input_path)

    if not input_file.exists():
        raise FileNotFoundError(f"Input metadata file not found: {input_path}")

    with input_file.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if isinstance(data, list):
        return data

    if isinstance(data, dict):
        if isinstance(data.get("files"), list):
            return data["files"]

        if isinstance(data.get("files_metadata"), list):
            return data["files_metadata"]

    raise ValueError(
        "Unsupported metadata format. Expected a list or a dict with 'files' / 'files_metadata'."
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Classify project files into AIS-RTS file types."
    )

    parser.add_argument(
        "--project-root",
        required=True,
        help="Root directory of the scanned project.",
    )

    parser.add_argument(
        "--input",
        required=True,
        help="Path to files metadata JSON.",
    )

    parser.add_argument(
        "--output",
        default="file_type_classifications.json",
        help="Output path for file type classifications JSON.",
    )

    return parser.parse_args()


def main() -> None:
    args = parse_args()

    files_metadata = load_files_metadata(args.input)

    classifier = FileClassifier(
        project_root=args.project_root,
        files_metadata=files_metadata,
    )

    classifications = classifier.classify_all()
    classifier.write_output(args.output, classifications)

    print(f"Classified {len(classifications)} files.")
    print(f"Output written to: {args.output}")


if __name__ == "__main__":
    main()