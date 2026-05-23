# ****************************************************************************************
# File: import_extractor.py
# Location: extractors/
# Description: Extracts Python import statements, classifies dependencies, and builds graph-ready dependency edges.
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# 
# Configuration:
#   - project_root: Root directory of the scanned project.
#   - files_metadata: File discovery metadata containing path, extension, and file_id.
#
# Dependencies:
#   - ast
#   - hashlib
#   - json
#   - pathlib.Path
#   - sys.stdlib_module_names when available
#
# Usage:
#   python3 import_extractor.py
#
# Notes:
#   - Designed for AIS-RTS extraction output.
#   - Keeps legacy output filenames: imports.json, external_dependencies.json, dependency_usages.json.
#   - Adds richer structured import records, stable IDs, stdlib classification, wildcard flags,
#     relative import resolution, and best-effort internal target file matching.
# ****************************************************************************************

import ast
import hashlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


class ImportExtractor:
    """
    Extracts Python imports and dependency relationships from project files.

    The extractor produces:
      - imports: one record per imported alias/name
      - external_dependencies: top-level third-party package names
      - dependency_usages: graph-ready internal dependency edges when resolvable
    """

    def __init__(self, project_root: str, files_metadata: List[Dict[str, Any]]):
        self.project_root = Path(project_root).resolve()
        self.files_metadata = files_metadata

        self.module_to_file: Dict[str, Dict[str, Any]] = self._build_module_to_file_map()
        self.internal_modules: Set[str] = set(self.module_to_file.keys())
        self.internal_roots: Set[str] = self._build_internal_roots()
        self.stdlib_modules: Set[str] = self._build_stdlib_module_set()

        self.imports: List[Dict[str, Any]] = []
        self.external_dependencies: Set[str] = set()
        self.dependency_usages: List[Dict[str, Any]] = []
        self.errors: List[Dict[str, Any]] = []

    def _build_stdlib_module_set(self) -> Set[str]:
        """Returns known standard-library top-level modules for classification."""
        stdlib = set(getattr(sys, "stdlib_module_names", set()))

        # Helpful fallback additions for older Python versions or embedded runtimes.
        stdlib.update(
            {
                "abc", "argparse", "ast", "asyncio", "base64", "collections", "contextlib",
                "copy", "csv", "dataclasses", "datetime", "decimal", "enum", "functools",
                "glob", "hashlib", "heapq", "importlib", "inspect", "io", "itertools",
                "json", "logging", "math", "multiprocessing", "operator", "os", "pathlib",
                "pickle", "platform", "queue", "random", "re", "shlex", "shutil", "signal",
                "socket", "sqlite3", "statistics", "string", "subprocess", "sys", "tempfile",
                "textwrap", "threading", "time", "traceback", "types", "typing", "unittest",
                "uuid", "warnings", "weakref", "xml", "zipfile",
            }
        )
        return stdlib

    def _build_module_to_file_map(self) -> Dict[str, Dict[str, Any]]:
        """Builds a map from dotted internal module names to file metadata."""
        module_map: Dict[str, Dict[str, Any]] = {}

        for file_info in self.files_metadata:
            if file_info.get("extension") != ".py":
                continue

            rel_path_value = file_info.get("path")
            if not rel_path_value:
                continue

            rel_path = Path(rel_path_value)
            module_parts = list(rel_path.with_suffix("").parts)

            if module_parts and module_parts[-1] == "__init__":
                module_parts.pop()

            if module_parts:
                module_name = ".".join(module_parts)
                module_map[module_name] = file_info

                # Also expose top-level package __init__.py as a package target.
                # Example: package/__init__.py -> package
                if rel_path.name == "__init__.py" and len(module_parts) == 1:
                    module_map[module_parts[0]] = file_info

        return module_map

    def _build_internal_roots(self) -> Set[str]:
        """Builds possible top-level roots from known internal modules."""
        roots: Set[str] = set()
        for module_name in self.module_to_file:
            root = module_name.split(".", 1)[0]
            if root:
                roots.add(root)
        return roots

    def extract(self) -> List[Dict[str, Any]]:
        """Iterates through Python files and extracts import information."""
        for file_info in self.files_metadata:
            if file_info.get("extension") != ".py":
                continue

            rel_path = file_info.get("path")
            if not rel_path:
                continue

            file_path = self.project_root / rel_path
            if file_path.exists():
                self._process_file(file_path, file_info)

        return self.imports

    def _process_file(self, file_path: Path, file_info: Dict[str, Any]) -> None:
        """Parses a single Python file for import statements."""
        try:
            source = file_path.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source, filename=str(file_path))
        except SyntaxError as exc:
            self._record_error(file_path, file_info, "SyntaxError", str(exc), getattr(exc, "lineno", None))
            return
        except OSError as exc:
            self._record_error(file_path, file_info, "OSError", str(exc), None)
            return
        except Exception as exc:  # Defensive guard for unusual parser/runtime failures.
            self._record_error(file_path, file_info, type(exc).__name__, str(exc), None)
            return

        source_module = self._module_name_from_file_info(file_info)

        # Only module-level imports are usually meaningful as dependency edges.
        # ast.walk would also capture imports inside functions; those can be added later as local imports.
        for node in tree.body:
            if isinstance(node, ast.Import):
                self._handle_import_node(file_info, source_module, node)
            elif isinstance(node, ast.ImportFrom):
                self._handle_import_from_node(file_info, source_module, node)

    def _record_error(
        self,
        file_path: Path,
        file_info: Dict[str, Any],
        error_type: str,
        message: str,
        line: Optional[int],
    ) -> None:
        """Records parse/read errors without stopping extraction."""
        self.errors.append(
            {
                "file_id": file_info.get("file_id"),
                "file_path": file_info.get("path", str(file_path)),
                "error_type": error_type,
                "message": message,
                "line": line,
            }
        )
        print(f"Error parsing imports in {file_path}: {error_type}: {message}")

    def _module_name_from_file_info(self, file_info: Dict[str, Any]) -> str:
        """Converts file metadata path into a dotted module path."""
        rel_path = Path(file_info.get("path", ""))
        module_parts = list(rel_path.with_suffix("").parts)
        if module_parts and module_parts[-1] == "__init__":
            module_parts.pop()
        return ".".join(module_parts)

    def _handle_import_node(self, file_info: Dict[str, Any], source_module: str, node: ast.Import) -> None:
        """Handles plain `import package` statements."""
        for alias in node.names:
            imported_module = alias.name
            self._add_import(
                file_info=file_info,
                source_module=source_module,
                module=imported_module,
                name=None,
                imported_name=imported_module,
                import_type="import",
                as_name=alias.asname,
                level=0,
                start_line=node.lineno,
                end_line=getattr(node, "end_lineno", node.lineno),
            )

    def _handle_import_from_node(self, file_info: Dict[str, Any], source_module: str, node: ast.ImportFrom) -> None:
        """Handles `from package import name` statements."""
        raw_module = node.module or ""
        resolved_module = self._resolve_from_module(source_module, raw_module, node.level)

        for alias in node.names:
            imported_name = f"{resolved_module}.{alias.name}" if resolved_module else alias.name
            self._add_import(
                file_info=file_info,
                source_module=source_module,
                module=resolved_module,
                name=alias.name,
                imported_name=imported_name,
                import_type="from_import",
                as_name=alias.asname,
                level=node.level,
                start_line=node.lineno,
                end_line=getattr(node, "end_lineno", node.lineno),
            )

    def _resolve_from_module(self, source_module: str, raw_module: str, level: int) -> str:
        """
        Resolves relative ImportFrom modules into best-effort absolute dotted modules.

        Examples:
          source_module="src.extractors.import_extractor", raw_module="utils", level=1
            -> "src.extractors.utils"
          source_module="src.extractors.sub.module", raw_module="helpers", level=2
            -> "src.extractors.helpers"
        """
        if level <= 0:
            return raw_module

        source_parts = source_module.split(".") if source_module else []

        # For a module file, one leading dot means current package, so remove the module filename.
        # Additional dots climb parent packages.
        trim_count = level
        base_parts = source_parts[:-trim_count] if trim_count <= len(source_parts) else []

        if raw_module:
            return ".".join(base_parts + raw_module.split("."))
        return ".".join(base_parts)

    def _add_import(
        self,
        file_info: Dict[str, Any],
        source_module: str,
        module: str,
        name: Optional[str],
        imported_name: str,
        import_type: str,
        as_name: Optional[str],
        level: int,
        start_line: int,
        end_line: int,
    ) -> None:
        """Classifies and records one imported alias/name."""
        file_id = file_info["file_id"]
        file_path = file_info["path"]
        is_relative = level > 0
        is_star_import = name == "*"
        top_level = self._top_level_module(module or imported_name)

        classification, target_module, target_file_info = self._classify_import(module, imported_name, is_relative)

        import_id = self._make_import_id(
            file_id=file_id,
            import_type=import_type,
            imported_name=imported_name,
            as_name=as_name,
            start_line=start_line,
        )

        import_record = {
            "import_id": import_id,
            "file_id": file_id,
            "file_path": file_path,
            "source_module": source_module,
            "module": module,
            "name": name,
            "imported_name": imported_name,
            "as_name": as_name,
            "import_type": import_type,
            "classification": classification,
            "top_level_package": top_level,
            "is_relative": is_relative,
            "relative_level": level,
            "is_star_import": is_star_import,
            "target_module": target_module,
            "target_file_id": target_file_info.get("file_id") if target_file_info else None,
            "target_file_path": target_file_info.get("path") if target_file_info else None,
            "start_line": start_line,
            "end_line": end_line,
            "risk_flags": self._risk_flags(is_star_import, classification, target_module),
        }
        self.imports.append(import_record)

        if classification == "third_party":
            self.external_dependencies.add(top_level)

        if classification in {"internal", "relative_internal"}:
            self.dependency_usages.append(
                {
                    "dependency_id": self._make_dependency_id(file_id, target_module or imported_name, start_line),
                    "source_file_id": file_id,
                    "source_file_path": file_path,
                    "source_module": source_module,
                    "target_name": imported_name,
                    "target_module": target_module,
                    "target_file_id": target_file_info.get("file_id") if target_file_info else None,
                    "target_file_path": target_file_info.get("path") if target_file_info else None,
                    "imported_symbol": name,
                    "classification": classification,
                    "edge_type": "imports",
                    "import_id": import_id,
                    "start_line": start_line,
                    "end_line": end_line,
                }
            )

    def _classify_import(
        self,
        module: str,
        imported_name: str,
        is_relative: bool,
    ) -> Tuple[str, Optional[str], Optional[Dict[str, Any]]]:
        """Classifies an import and resolves internal target metadata when possible."""
        candidates = self._target_candidates(module, imported_name)

        for candidate in candidates:
            if candidate in self.module_to_file:
                classification = "relative_internal" if is_relative else "internal"
                return classification, candidate, self.module_to_file[candidate]

        # Importing a package member from a known module:
        # from package.module import Symbol -> package.module is the target file.
        if module in self.module_to_file:
            classification = "relative_internal" if is_relative else "internal"
            return classification, module, self.module_to_file[module]

        top_level = self._top_level_module(module or imported_name)

        # If the top-level root is known to the project, classify as internal but unresolved.
        if top_level in self.internal_roots or is_relative:
            classification = "relative_internal" if is_relative else "internal"
            return classification, module or imported_name, None

        if top_level in self.stdlib_modules:
            return "stdlib", None, None

        return "third_party", None, None

    def _target_candidates(self, module: str, imported_name: str) -> List[str]:
        """Returns possible internal module targets, most specific first."""
        candidates: List[str] = []

        if imported_name:
            candidates.append(imported_name)

        if module:
            candidates.append(module)

            # For `from package import module`, imported_name may be package.module.
            # Keep progressively less specific candidates for graceful matching.
            parts = imported_name.split(".") if imported_name else []
            while len(parts) > 1:
                parts.pop()
                candidates.append(".".join(parts))

        # De-duplicate while preserving order.
        seen: Set[str] = set()
        unique: List[str] = []
        for candidate in candidates:
            if candidate and candidate not in seen:
                seen.add(candidate)
                unique.append(candidate)
        return unique

    def _top_level_module(self, name: str) -> str:
        """Returns the top-level module/package for a dotted import name."""
        return name.split(".", 1)[0] if name else ""

    def _risk_flags(self, is_star_import: bool, classification: str, target_module: Optional[str]) -> List[str]:
        """Adds lightweight risk markers for ambiguous imports."""
        flags: List[str] = []
        if is_star_import:
            flags.append("wildcard_import")
        if classification in {"internal", "relative_internal"} and not target_module:
            flags.append("unresolved_internal_import")
        return flags

    def _make_import_id(
        self,
        file_id: str,
        import_type: str,
        imported_name: str,
        as_name: Optional[str],
        start_line: int,
    ) -> str:
        """Creates a stable import identifier."""
        raw = f"{file_id}:{import_type}:{imported_name}:{as_name or ''}:{start_line}"
        return f"imp_{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:16]}"

    def _make_dependency_id(self, source_file_id: str, target_name: str, start_line: int) -> str:
        """Creates a stable internal dependency edge identifier."""
        raw = f"{source_file_id}:imports:{target_name}:{start_line}"
        return f"dep_{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:16]}"

    def save(self, output_dir: str) -> Path:
        """Saves all extracted import/dependency data to JSON files."""
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        with (out_path / "imports.json").open("w", encoding="utf-8") as f:
            json.dump(self.imports, f, indent=2)

        with (out_path / "external_dependencies.json").open("w", encoding="utf-8") as f:
            json.dump(sorted(self.external_dependencies), f, indent=2)

        with (out_path / "dependency_usages.json").open("w", encoding="utf-8") as f:
            json.dump(self.dependency_usages, f, indent=2)

        if self.errors:
            with (out_path / "import_errors.json").open("w", encoding="utf-8") as f:
                json.dump(self.errors, f, indent=2)

        return out_path


if __name__ == "__main__":
    files_path = Path("data/extracted/files.json")
    if not files_path.exists():
        print("Error: files.json not found. Run discovery first.")
    else:
        with files_path.open("r", encoding="utf-8") as f:
            files_data = json.load(f)

        extractor = ImportExtractor(".", files_data)
        print("Starting import extraction...")
        imports = extractor.extract()
        output_path = extractor.save("data/extracted")
        print(f"Extraction complete. Found {len(imports)} imports.")
        print(f"External third-party dependencies: {len(extractor.external_dependencies)}")
        print(f"Internal dependency edges: {len(extractor.dependency_usages)}")
        if extractor.errors:
            print(f"Files with import extraction errors: {len(extractor.errors)}")
        print(f"Results saved to {output_path}/")
