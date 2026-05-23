# ****************************************************************************************
# File: config_extractor.py
# Location: extractors/
# Description: Extracts configuration key usage and configuration dependency signals from
#              Python source files using the AST. Designed for AIS-RTS scope intelligence.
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
#   - Python standard library: ast, hashlib, json, pathlib, typing
#
# Usage:
#   python3 config_extractor.py
#
# Notes:
#   - Detects common environment, settings, config-dict, and ConfigLoader patterns.
#   - Produces graph-friendly config usage records with stable IDs.
#   - Saves config_keys.json, config_usages.json, and config_errors.json.
# ****************************************************************************************

import ast
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


CONFIG_OBJECT_NAMES: Set[str] = {"settings", "config", "cfg"}
CONFIG_GET_METHODS: Set[str] = {"get", "get_config"}
CONFIG_LOADER_METHODS: Set[str] = {
    "get_config",
    "get_db_config",
    "get_api_key",
    "get_api_config",
    "get_prompt_path",
    "get_system_dir",
    "get_base_path",
    "load_config",
}
ATTRIBUTE_SKIP_NAMES: Set[str] = {
    "get",
    "get_config",
    "getenv",
    "setdefault",
    "environ",
    "items",
    "keys",
    "values",
}


class ConfigVisitor(ast.NodeVisitor):
    """
    AST visitor to detect configuration usage in Python files.
    """

    def __init__(self, file_id: str, file_path: str):
        self.file_id = file_id
        self.file_path = file_path
        self.found_keys: Set[str] = set()
        self.usages: List[Dict[str, Any]] = []
        self._seen_usage_ids: Set[str] = set()

    def _stable_usage_id(
        self,
        config_key: str,
        access_type: str,
        start_line: int,
        col_offset: Optional[int],
        source_object: str,
        source_method: str,
    ) -> str:
        raw = ":".join(
            [
                self.file_id,
                self.file_path,
                config_key,
                access_type,
                str(start_line),
                str(col_offset if col_offset is not None else ""),
                source_object,
                source_method,
            ]
        )
        return "cfg_" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]

    def _string_constant(self, node: ast.AST) -> Optional[str]:
        """Returns a string constant value from an AST node, if available."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        return None

    def _record_usage(
        self,
        key: Optional[str],
        node: ast.AST,
        access_type: str,
        source_object: str = "",
        source_method: str = "",
        is_mutation: bool = False,
        confidence: str = "high",
        risk_flags: Optional[List[str]] = None,
    ) -> None:
        """Records a found config key or config access pattern."""
        if not key:
            return

        start_line = getattr(node, "lineno", None)
        if start_line is None:
            return

        end_line = getattr(node, "end_lineno", start_line)
        col_offset = getattr(node, "col_offset", None)
        risk_flags = risk_flags or []

        usage_id = self._stable_usage_id(
            config_key=key,
            access_type=access_type,
            start_line=start_line,
            col_offset=col_offset,
            source_object=source_object,
            source_method=source_method,
        )

        if usage_id in self._seen_usage_ids:
            return

        self._seen_usage_ids.add(usage_id)
        self.found_keys.add(key)
        self.usages.append(
            {
                "usage_id": usage_id,
                "file_id": self.file_id,
                "file_path": self.file_path,
                "config_key": key,
                "access_type": access_type,
                "source_object": source_object,
                "source_method": source_method,
                "start_line": start_line,
                "end_line": end_line,
                "is_mutation": is_mutation,
                "confidence": confidence,
                "risk_flags": risk_flags,
            }
        )

    def _is_os_environ_attribute(self, node: ast.AST) -> bool:
        """Returns True for AST representing os.environ."""
        return (
            isinstance(node, ast.Attribute)
            and node.attr == "environ"
            and isinstance(node.value, ast.Name)
            and node.value.id == "os"
        )

    def _is_config_loader_call_target(self, node: ast.AST) -> bool:
        """Detects ConfigLoader() call targets used before a method call."""
        if not isinstance(node, ast.Call):
            return False

        func = node.func
        if isinstance(func, ast.Name):
            return func.id == "ConfigLoader"
        if isinstance(func, ast.Attribute):
            return func.attr == "ConfigLoader"
        return False

    def _looks_like_config_loader_name(self, node: ast.AST) -> bool:
        """Detects common variable names used for config loader instances."""
        if not isinstance(node, ast.Name):
            return False

        lowered = node.id.lower()
        return lowered in {"loader", "config_loader", "configloader"} or lowered.endswith(
            "config_loader"
        )

    def visit_Call(self, node: ast.Call) -> None:
        """Detects calls like os.getenv('KEY'), os.environ.get('KEY'), or config.get('KEY')."""
        if isinstance(node.func, ast.Attribute):
            func_attr = node.func.attr
            func_value = node.func.value

            # Pattern: os.getenv("KEY")
            if (
                isinstance(func_value, ast.Name)
                and func_value.id == "os"
                and func_attr == "getenv"
            ):
                key = self._string_constant(node.args[0]) if node.args else None
                risk_flags = []
                if key and len(node.args) < 2 and not node.keywords:
                    risk_flags.append("optional_env_without_default")
                self._record_usage(
                    key,
                    node,
                    access_type="env_get",
                    source_object="os",
                    source_method="getenv",
                    risk_flags=risk_flags,
                )

            # Pattern: os.environ.get("KEY") / os.environ.setdefault("KEY", value)
            elif self._is_os_environ_attribute(func_value) and func_attr in {
                "get",
                "setdefault",
            }:
                key = self._string_constant(node.args[0]) if node.args else None
                access_type = (
                    "env_environ_get"
                    if func_attr == "get"
                    else "env_environ_setdefault"
                )
                risk_flags = []
                if key and func_attr == "get" and len(node.args) < 2 and not node.keywords:
                    risk_flags.append("optional_env_without_default")
                self._record_usage(
                    key,
                    node,
                    access_type=access_type,
                    source_object="os.environ",
                    source_method=func_attr,
                    is_mutation=func_attr == "setdefault",
                    risk_flags=risk_flags,
                )

            # Pattern: settings.get("KEY"), config.get("KEY"), cfg.get("KEY")
            elif (
                isinstance(func_value, ast.Name)
                and func_value.id in CONFIG_OBJECT_NAMES
                and func_attr in CONFIG_GET_METHODS
            ):
                key = self._string_constant(node.args[0]) if node.args else None
                self._record_usage(
                    key,
                    node,
                    access_type=f"{func_value.id}_{func_attr}",
                    source_object=func_value.id,
                    source_method=func_attr,
                )

            # Pattern: loader.get_db_config(), config_loader.get_config("file.json")
            elif (
                func_attr in CONFIG_LOADER_METHODS
                and self._looks_like_config_loader_name(func_value)
            ):
                key = self._string_constant(node.args[0]) if node.args else func_attr
                confidence = "high" if node.args else "medium"
                self._record_usage(
                    key,
                    node,
                    access_type="config_loader_method",
                    source_object=getattr(func_value, "id", "config_loader"),
                    source_method=func_attr,
                    confidence=confidence,
                )

            # Pattern: ConfigLoader().get_db_config(), ConfigLoader().get_config("file.json")
            elif (
                func_attr in CONFIG_LOADER_METHODS
                and self._is_config_loader_call_target(func_value)
            ):
                key = self._string_constant(node.args[0]) if node.args else func_attr
                confidence = "high" if node.args else "medium"
                self._record_usage(
                    key,
                    node,
                    access_type="config_loader_method",
                    source_object="ConfigLoader",
                    source_method=func_attr,
                    confidence=confidence,
                )

        self.generic_visit(node)

    def visit_Subscript(self, node: ast.Subscript) -> None:
        """Detects subscript access like os.environ['KEY'] or config['KEY']."""
        key = self._string_constant(node.slice)
        if key is None:
            self.generic_visit(node)
            return

        is_mutation = isinstance(node.ctx, (ast.Store, ast.Del))

        # Pattern: os.environ["KEY"]
        if self._is_os_environ_attribute(node.value):
            risk_flags = []
            access_type = "env_environ_subscript"
            if isinstance(node.ctx, ast.Store):
                access_type = "env_set"
            elif isinstance(node.ctx, ast.Del):
                access_type = "env_delete"
            else:
                risk_flags.append("required_env_without_default")

            self._record_usage(
                key,
                node,
                access_type=access_type,
                source_object="os.environ",
                source_method="subscript",
                is_mutation=is_mutation,
                risk_flags=risk_flags,
            )

        # Pattern: settings["KEY"], config["KEY"], cfg["KEY"]
        elif isinstance(node.value, ast.Name) and node.value.id in CONFIG_OBJECT_NAMES:
            source_object = node.value.id
            self._record_usage(
                key,
                node,
                access_type=f"{source_object}_subscript",
                source_object=source_object,
                source_method="subscript",
                is_mutation=is_mutation,
            )

        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute) -> None:
        """Detects attribute access like settings.DATABASE_URL or config.SECRET_KEY."""
        if (
            isinstance(node.value, ast.Name)
            and node.value.id in CONFIG_OBJECT_NAMES
            and node.attr not in ATTRIBUTE_SKIP_NAMES
        ):
            source_object = node.value.id
            is_mutation = isinstance(node.ctx, (ast.Store, ast.Del))
            self._record_usage(
                node.attr,
                node,
                access_type=f"{source_object}_attribute",
                source_object=source_object,
                source_method="attribute",
                is_mutation=is_mutation,
                confidence="medium",
            )

        self.generic_visit(node)


class ConfigExtractor:
    """
    Extracts configuration keys and their usages from Python files.
    """

    def __init__(self, project_root: str, files_metadata: List[Dict[str, Any]]):
        self.project_root = Path(project_root).resolve()
        self.files_metadata = files_metadata
        self.config_keys: Set[str] = set()
        self.config_usages: List[Dict[str, Any]] = []
        self.config_errors: List[Dict[str, Any]] = []

    def extract(self) -> List[Dict[str, Any]]:
        """Iterates through Python files and extracts config information."""
        for file_info in self.files_metadata:
            if file_info.get("extension") != ".py":
                continue

            rel_path = file_info.get("path")
            if not rel_path:
                continue

            file_path = self.project_root / rel_path
            if file_path.exists():
                self._process_file(file_path, file_info)

        return self.config_usages

    def _record_error(
        self,
        file_path: Path,
        file_info: Dict[str, Any],
        error: Exception,
    ) -> None:
        """Records parser or file-read errors for diagnostics."""
        self.config_errors.append(
            {
                "file_id": file_info.get("file_id"),
                "file_path": file_info.get("path", str(file_path)),
                "error_type": type(error).__name__,
                "error_message": str(error),
            }
        )

    def _process_file(self, file_path: Path, file_info: Dict[str, Any]) -> None:
        """Parses a single Python file for config usage."""
        try:
            source = file_path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source, filename=str(file_path))

            visitor = ConfigVisitor(
                file_id=file_info["file_id"],
                file_path=file_info.get("path", str(file_path)),
            )
            visitor.visit(tree)

            self.config_keys.update(visitor.found_keys)
            self.config_usages.extend(visitor.usages)

        except (SyntaxError, UnicodeError, OSError) as error:
            self._record_error(file_path, file_info, error)
            print(f"Error parsing config in {file_path}: {error}")
        except Exception as error:
            self._record_error(file_path, file_info, error)
            print(f"Unexpected error parsing config in {file_path}: {error}")

    def save(self, output_dir: str) -> Path:
        """Saves extracted config data to JSON files."""
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        with open(out_path / "config_keys.json", "w", encoding="utf-8") as f:
            json.dump(sorted(self.config_keys), f, indent=2)

        with open(out_path / "config_usages.json", "w", encoding="utf-8") as f:
            json.dump(self.config_usages, f, indent=2)

        with open(out_path / "config_errors.json", "w", encoding="utf-8") as f:
            json.dump(self.config_errors, f, indent=2)

        return out_path


if __name__ == "__main__":
    files_path = Path("data/extracted/files.json")
    if not files_path.exists():
        print("Error: files.json not found. Run discovery first.")
    else:
        with files_path.open("r", encoding="utf-8") as f:
            files_data = json.load(f)

        extractor = ConfigExtractor(".", files_data)
        print("Starting config extraction...")
        usages = extractor.extract()
        output_path = extractor.save("data/extracted")
        print(f"Extraction complete. Found {len(extractor.config_keys)} unique keys.")
        print(f"Total usages found: {len(usages)}")
        print(f"Errors found: {len(extractor.config_errors)}")
        print(f"Results saved to {output_path}/")
