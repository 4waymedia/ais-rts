# ****************************************************************************************
# File: endpoint_extractor.py
# Location: extractors/
# Description: Extracts endpoint definitions (API routes, CLI commands, worker tasks) 
#              from Python source files using regex. Designed for AIS-RTS scope intelligence.
# Author: AI Agent
# Created: 2026-05-23
# Updated: 2026-05-23
#
# Configuration:
#   - project_root: Root directory of the scanned project.
#   - files_metadata: File discovery metadata, including file_id, path, and extension.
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
# ****************************************************************************************

import re
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


class EndpointExtractor:
    """
    Extracts endpoint definitions (API routes, CLI commands, worker tasks) from Python files.
    """

    def __init__(self, project_root: str, files_metadata: List[Dict[str, Any]]):
        self.project_root = Path(project_root).resolve()
        self.files_metadata = files_metadata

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
        return f"ep_{hashlib.sha1(name.encode('utf-8')).hexdigest()[:12]}"

    def _make_usage_id(self, endpoint_id: str, file_id: str, line: int) -> str:
        raw = f"{endpoint_id}:{file_id}:{line}"
        return f"use_{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12]}"

    def _record_endpoint(self, name: str, endpoint_type: str, identifier: str):
        if name not in self.endpoints:
            endpoint_id = self._make_endpoint_id(name)
            self.endpoints[name] = {
                "endpoint_id": endpoint_id,
                "name": name,
                "endpoint_type": endpoint_type,
                "identifier": identifier,
                "description": f"Detected via regex as {endpoint_type}"
            }

    def _record_usage(self, name: str, file_info: Dict[str, Any], line: int):
        if name not in self.endpoints:
            # Fallback if we found a usage but haven't defined the endpoint yet
            self._record_endpoint(name, "unknown", name)

        endpoint = self.endpoints[name]
        file_id = file_info["file_id"]
        file_path = file_info["path"]
        
        usage_id = self._make_usage_id(endpoint["endpoint_id"], file_id, line)
        
        self.usages.append({
            "usage_id": usage_id,
            "endpoint_id": endpoint["endpoint_id"],
            "file_id": file_id,
            "file_path": file_path,
            "start_line": line,
            "edge_type": "ENTRYPOINT_TO" # Defaulting to ENTRYPOINT_TO for simplicity in V1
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

                # Check API Routes
                for match in self.api_pattern.finditer(line):
                    obj = match.group("obj")
                    method = match.group("method").lower()
                    path = match.group("path")
                    
                    # If it's 'route', we might want to infer method from something else, 
                    # but for now we'll just use the path as identifier.
                    endpoint_name = f"{obj}_{method}_{path.replace('/', '_').strip('_')}"
                    endpoint_type = "api_route"
                    identifier = path
                    
                    self._record_endpoint(endpoint_name, endpoint_type, identifier)
                    self._record_usage(endpoint_name, file_info, line_num)

                # Check CLI Commands
                for match in self.cli_pattern.finditer(line):
                    obj = match.group("obj")
                    method = match.group("method").lower()
                    
                    endpoint_name = f"cli_{obj}_{method}"
                    endpoint_type = "cli_command"
                    identifier = method # Simplified
                    
                    self._record_endpoint(endpoint_name, endpoint_type, identifier)
                    self._record_usage(endpoint_name, file_info, line_num)

                # Check Worker Tasks
                for match in self.worker_pattern.finditer(line):
                    obj = match.group("obj")
                    
                    endpoint_name = f"worker_{obj}_task"
                    endpoint_type = "worker_job"
                    identifier = "background_task"
                    
                    self._record_endpoint(endpoint_name, endpoint_type, identifier)
                    self._record_usage(endpoint_name, file_info, line_num)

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

        # Save endpoints
        with open(out_path / "endpoints.json", "w", encoding="utf-8") as f:
            json.dump(list(self.endpoints.values()), f, indent=2)

        # Save usages
        with open(out_path / "endpoint_usages.json", "w", encoding="utf-8") as f:
            json.dump(self.usages, f, indent=2)

        # Save errors
        if self.errors:
            with open(out_path / "endpoint_errors.json", "w", encoding="utf-8") as f:
                json.dump(self.errors, f, indent=2)

        return out_path


if __name__ == "__main__":
    files_path = Path("data/extracted/files.json")
    if not files_path.exists():
        print("Error: files.json not found. Run discovery first.")
    else:
        with files_path.open("r", encoding="utf-8") as f:
            files_data = json.load(f)

        extractor = EndpointExtractor(".", files_data)
        print("Starting endpoint extraction...")
        usages = extractor.extract()
        output_path = extractor.save("data/extracted")
        print(f"Extraction complete. Found {len(extractor.endpoints)} unique endpoints.")
        print(f"Total usages found: {len(usages)}")
        print(f"Errors found: {len(extractor.errors)}")
        print(f"Results saved to {output_path}/")
