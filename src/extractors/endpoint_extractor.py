# ****************************************************************************************
# File: endpoint_extractor.py
# Location: extractors/
# Description: Extracts endpoint definitions (API routes, CLI commands, worker tasks) 
#              from Python source files using regex. Designed for AIS-RTS scope intelligence.
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
#
# Configuration:
#   - project_root: Root directory of the scanned project.
#   - files_metadata: File discovery metadata, including file_id, path, and extension.
#   - project_id: Stable project identifier from the project manifest.
#
# Dependencies:
#   - Python standard library: re, hashlib, json, pathlib, typing
#
# Usage:
#   python3 endpoint_extractor.py
#
# Notes:
#   - Detects common web framework routes (FastAPI, Flask).
#   - Detects CLI command decorators (Click, Typer).
#   - Detects background task decorators (Celery).
#   - Produces endpoints.json and endpoint_usages.json.
#   - Conforms to canonical JSON contracts (docs/04_canonical_json_contracts.md §16).
# ****************************************************************************************

import re
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


class EndpointExtractor:
    """
    Extracts endpoint definitions (API routes, CLI commands, worker tasks) from Python files.
    Output conforms to the AIS-RTS Endpoint Contract (docs/04_canonical_json_contracts.md §16).
    """

    def __init__(self, project_root: str, files_metadata: List[Dict[str, Any]], project_id: str = "unknown"):
        self.project_root = Path(project_root).resolve()
        self.files_metadata = files_metadata
        self.project_id = project_id

        # 1. API Routes (FastAPI/Flask style)
        # Matches: @app.get("/path"), @router.post("/path"), @blueprint.route("/path")
        self.api_pattern = re.compile(
            r"@(?P<obj>\w+)\.(?P<method>get|post|put|delete|patch|options|head|trace|route)\s*\(\s*['\"](?P<path>[^'\"]+)['\"]",
            re.IGNORECASE
        )

        # 2. CLI Commands (Click/Typer style)
        # Matches: @click.command(), @typer.command(), @click.group()
        self.cli_pattern = re.compile(
            r"@(?P<obj>click|typer)\.(?P<method>command|group|option|argument)",
            re.IGNORECASE
        )

        # 3. Worker Tasks (Celery style)
        # Matches: @app.task, @celery.task, @task
        self.worker_pattern = re.compile(
            r"@(?P<obj>app|celery|task)\.task",
            re.IGNORECASE
        )

        self.endpoints: Dict[str, Dict[str, Any]] = {}  # endpoint_id -> metadata
        self.usages: List[Dict[str, Any]] = []
        self.errors: List[Dict[str, Any]] = []

    def _make_endpoint_id(self, name: str) -> str:
        """
        Generate a deterministic endpoint ID.
        Uses SHA-1 prefix to ensure stable IDs across runs.
        Conforms to canonical contract: endpoint_id = "ep_" + 12-char hex digest.
        """
        return f"ep_{hashlib.sha1(name.encode('utf-8')).hexdigest()[:12]}"

    def _make_binding_id(self, endpoint_id: str, file_id: str, line: int) -> str:
        """
        Generate a deterministic endpoint binding ID.
        Conforms to canonical contract: endpoint_binding_id = "epbind_" + 12-char hex digest.
        """
        raw = f"{endpoint_id}:{file_id}:{line}"
        return f"epbind_{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12]}"

    def _look_ahead_for_def_and_docstring(self, lines: List[str], current_line: int) -> Tuple[Optional[str], Optional[str]]:
        """
        Look ahead from a decorator line to find the next function definition
        and extract its name and docstring.

        Skips blank lines and intermediate decorators.
        Returns (function_name, docstring_summary) or (None, None) if not found.
        """
        for j in range(current_line, min(current_line + 10, len(lines))):
            stripped = lines[j].strip()

            # Match def or async def
            def_match = re.match(r"^(?:async\s+)?def\s+(\w+)\s*\(", stripped)
            if def_match:
                func_name = def_match.group(1)
                # Look for docstring in the next few lines
                for k in range(j + 1, min(j + 10, len(lines))):
                    line_stripped = lines[k].strip()
                    if line_stripped.startswith("#") or not line_stripped:
                        continue
                    doc_match = re.search(r'"""(.+?)"""', line_stripped)
                    if doc_match:
                        return func_name, doc_match.group(1).strip()
                    doc_match = re.search(r"'''(.+?)'''", line_stripped)
                    if doc_match:
                        return func_name, doc_match.group(1).strip()
                    # First non-blank, non-comment line without docstring -> no docstring
                    break
                return func_name, None

            # Stop if we hit another decorator (means there's no function after this one)
            if stripped.startswith("@"):
                return None, None

        return None, None

    def _record_endpoint(self, name: str, endpoint_type: str, identifier: str, description: Optional[str] = None):
        """
        Record an endpoint conforming to the Endpoint Contract (§16).
        Only adds the description field if a real docstring was found.
        """
        if name not in self.endpoints:
            endpoint_id = self._make_endpoint_id(name)
            record = {
                "endpoint_id": endpoint_id,
                "project_id": self.project_id,
                "name": name,
                "endpoint_type": endpoint_type,
                "identifier": identifier,
            }
            if description:
                record["description"] = description
            self.endpoints[name] = record

    def _record_binding(self, name: str, file_info: Dict[str, Any], line: int, target_kind: str = "file", target_id: Optional[str] = None):
        """
        Record an endpoint binding conforming to the Endpoint Binding Contract (§17).

        Args:
            name: Endpoint name.
            file_info: Metadata for the file containing the binding.
            line: Line number where the decorator was found.
            target_kind: "file" or "symbol" — what the endpoint binds to.
            target_id: The file_id or symbol_id being bound. Falls back to file_info["file_id"].
        """
        if name not in self.endpoints:
            # Fallback if we found a usage but haven't defined the endpoint yet
            self._record_endpoint(name, "unknown", name)

        endpoint = self.endpoints[name]
        file_id = file_info["file_id"]
        file_path = file_info["path"]

        # Default target is the file itself
        if target_id is None:
            target_id = file_id

        binding_id = self._make_binding_id(endpoint["endpoint_id"], file_id, line)

        self.usages.append({
            "endpoint_binding_id": binding_id,
            "project_id": self.project_id,
            "endpoint_id": endpoint["endpoint_id"],
            "target_kind": target_kind,
            "target_id": target_id,
            "target_path": file_path,
            "binding_type": "entrypoint_to"
        })

    def extract(self) -> List[Dict[str, Any]]:
        """
        Iterate over all Python files in the metadata and extract endpoints.
        Returns the list of endpoint usages.
        """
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
        """
        Process a single Python file for endpoint decorators.
        For each decorator found, looks ahead to capture the decorated function's
        actual name and docstring for improved naming and descriptions.
        """
        try:
            source = file_path.read_text(encoding="utf-8", errors="replace")
            lines = source.splitlines()

            for i, line in enumerate(lines):
                line_num = i + 1

                # --- API Routes ---
                for match in self.api_pattern.finditer(line):
                    obj = match.group("obj")
                    method = match.group("method").lower()
                    path = match.group("path")

                    # Look ahead for the decorated function name and docstring
                    func_name, docstring = self._look_ahead_for_def_and_docstring(lines, i)

                    # Use the function name if available, otherwise generate from decorator
                    if func_name:
                        endpoint_name = func_name
                    else:
                        endpoint_name = f"{obj}_{method}_{path.replace('/', '_').strip('_')}"

                    endpoint_type = "api_route"
                    identifier = path
                    description = docstring

                    self._record_endpoint(endpoint_name, endpoint_type, identifier, description)
                    self._record_binding(endpoint_name, file_info, line_num, target_kind="file")

                # --- CLI Commands ---
                for match in self.cli_pattern.finditer(line):
                    obj = match.group("obj")
                    method = match.group("method").lower()

                    # Look ahead for the decorated function name and docstring
                    func_name, docstring = self._look_ahead_for_def_and_docstring(lines, i)

                    if func_name:
                        endpoint_name = func_name
                    else:
                        endpoint_name = f"cli_{obj}_{method}"

                    endpoint_type = "cli_command"
                    identifier = method
                    description = docstring

                    self._record_endpoint(endpoint_name, endpoint_type, identifier, description)
                    self._record_binding(endpoint_name, file_info, line_num, target_kind="file")

                # --- Worker Tasks ---
                for match in self.worker_pattern.finditer(line):
                    obj = match.group("obj")

                    # Look ahead for the decorated function name and docstring
                    func_name, docstring = self._look_ahead_for_def_and_docstring(lines, i)

                    if func_name:
                        endpoint_name = func_name
                    else:
                        endpoint_name = f"worker_{obj}_task"

                    endpoint_type = "worker_job"
                    identifier = "background_task"
                    description = docstring

                    self._record_endpoint(endpoint_name, endpoint_type, identifier, description)
                    self._record_binding(endpoint_name, file_info, line_num, target_kind="file")

        except Exception as e:
            self.errors.append({
                "file_id": file_info.get("file_id"),
                "file_path": file_info.get("path", str(file_path)),
                "error_type": type(e).__name__,
                "error_message": str(e),
            })
            print(f"Error processing {file_path}: {e}")

    def save(self, output_dir: str) -> Path:
        """
        Save extracted endpoints and bindings to the canonical output directory.
        
        Outputs:
          - endpoints.json           (list of endpoint records conforming to §16)
          - endpoint_bindings.json   (list of endpoint binding records conforming to §17)
          - endpoint_errors.json     (if any errors occurred)
        """
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        # Save endpoints (canonical contract §16)
        with open(out_path / "endpoints.json", "w", encoding="utf-8") as f:
            json.dump(list(self.endpoints.values()), f, indent=2)

        # Save endpoint bindings (canonical contract §17)
        with open(out_path / "endpoint_bindings.json", "w", encoding="utf-8") as f:
            json.dump(self.usages, f, indent=2)

        # Save errors
        if self.errors:
            with open(out_path / "endpoint_errors.json", "w", encoding="utf-8") as f:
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
                # Use project_name as the stable project_id if project_id not present
                project_id = manifest.get("project_id", manifest.get("project_name", "unknown"))
            except Exception as e:
                print(f"Warning: Could not read manifest: {e}")

        with files_path.open("r", encoding="utf-8") as f:
            files_data = json.load(f)

        extractor = EndpointExtractor(".", files_data, project_id=project_id)
        print("Starting endpoint extraction...")
        usages = extractor.extract()
        output_path = extractor.save("data/extracted")
        print(f"Extraction complete. Found {len(extractor.endpoints)} unique endpoints.")
        print(f"Total usages found: {len(usages)}")
        print(f"Errors found: {len(extractor.errors)}")
        print(f"Results saved to {output_path}/")