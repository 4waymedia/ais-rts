import json
import hashlib
import os
from pathlib import Path
from typing import Dict, Any, List, Set

class FileDiscoveryExtractor:
    """
    Discovers files and folders in the project, generating stable IDs and metadata.
    """

    def __init__(self, project_root: str, manifest: Dict[str, Any]):
        self.project_root = Path(project_root).resolve()
        self.included_paths = [self.project_root / p for p in manifest.get("included_paths", ["."])]
        self.excluded_paths = [self.project_root / p for p in manifest.get("excluded_paths", [])]
        
        self.folders: List[Dict[str, Any]] = []
        self.files: List[Dict[str, Any]] = []

    def _generate_id(self, path: Path) -> str:
        """Generates a stable, deterministic ID based on the normalized relative path."""
        relative_path = path.relative_to(self.project_root)
        return hashlib.sha256(str(relative_path).encode("utf-8")).hexdigest()[:16]

    def _get_file_stats(self, filepath: Path) -> Tuple[str, int]:
        """Reads file once, computes SHA-256 hash and line count in a single pass.
        
        Returns (hash_hex, line_count). For non-text files, skips line counting.
        """
        hasher = hashlib.sha256()
        line_count = 0
        is_text = filepath.suffix in {".py", ".js", ".ts", ".tsx", ".jsx", ".json", ".yaml", ".yml",
                                       ".md", ".txt", ".rst", ".cfg", ".toml", ".ini", ".html",
                                       ".css", ".scss", ".less", ".sh", ".bat", ".ps1", ".xml",
                                       ".sql", ".graphql", ".proto", ".env", ".gitignore", ".yml"}
        try:
            with open(filepath, "rb") as f:
                # Read first 8KB to determine if binary
                first_chunk = f.read(8192)
                hasher.update(first_chunk)
                
                # Detect binary: if null byte in first chunk, skip line counting
                if is_text and b"\x00" not in first_chunk:
                    line_count = first_chunk.count(b"\n")
                
                # Read remainder
                for chunk in iter(lambda: f.read(65536), b""):
                    hasher.update(chunk)
                    if is_text:
                        line_count += chunk.count(b"\n")
                        
                # If file doesn't end with newline, still counts as one line
                if is_text and first_chunk and not first_chunk.endswith(b"\n"):
                    line_count += 1
                    
        except (OSError, PermissionError):
            pass  # Return empty hash and line_count=0 for unreadable files
            
        return hasher.hexdigest(), line_count

    def _is_excluded(self, path: Path) -> bool:
        """Checks if a path is in the excluded list."""
        for excluded in self.excluded_paths:
            if path == excluded or excluded in path.parents:
                return True
        return False

    def discover(self) -> None:
        """Traverses the filesystem and populates folders and files lists."""
        visited_folders: Set[str] = set()
        py_count = 0
        total_files = 0

        for base_path in self.included_paths:
            if not base_path.exists():
                continue

            for root, dirs, files in os.walk(base_path):
                current_root = Path(root).resolve()

                # Filter directories in-place to prevent os.walk from descending into excluded ones
                dirs[:] = [d for d in dirs if not self._is_excluded(current_root / d)]

                if self._is_excluded(current_root):
                    continue

                # 1. Process Folder
                folder_id = self._generate_id(current_root)
                if folder_id not in visited_folders:
                    parent_path = current_root.parent
                    parent_id = self._generate_id(parent_path) if parent_path.is_relative_to(self.project_root) else "root"
                    
                    self.folders.append({
                        "folder_id": folder_id,
                        "path": str(current_root.relative_to(self.project_root)),
                        "name": current_root.name,
                        "parent_id": parent_id
                    })
                    visited_folders.add(folder_id)

                # 2. Process Files
                for file in files:
                    file_path = current_root / file
                    if self._is_excluded(file_path):
                        continue

                    try:
                        stats = file_path.stat()
                        file_hash, line_count = self._get_file_stats(file_path)
                        self.files.append({
                            "file_id": self._generate_id(file_path),
                            "path": str(file_path.relative_to(self.project_root)),
                            "name": file,
                            "extension": file_path.suffix,
                            "size_bytes": stats.st_size,
                            "line_count": line_count,
                            "hash": file_hash
                        })
                        total_files += 1
                        if file_path.suffix == ".py":
                            py_count += 1
                            if py_count % 50 == 0:
                                print(f"    ... {py_count} Python files processed ({total_files} total)...", flush=True)
                    except Exception as e:
                        print(f"Error processing file {file_path}: {e}")
        print(f"    Scanned {total_files} files ({py_count} Python) across {len(visited_folders)} folders", flush=True)

    def save(self, output_dir: str) -> None:
        """Saves the discovered folders and files to JSON."""
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)

        with open(out_path / "folders.json", "w", encoding="utf-8") as f:
            json.dump(self.folders, f, indent=2)

        with open(out_path / "files.json", "w", encoding="utf-8") as f:
            json.dump(self.files, f, indent=2)

if __name__ == "__main__":
    # Test execution
    manifest_path = Path("data/extracted/project_manifest.json")
    if not manifest_path.exists():
        print("Error: project_manifest.json not found. Run the manifest extractor first.")
    else:
        with open(manifest_path, "r") as f:
            manifest_data = json.load(f)

        extractor = FileDiscoveryExtractor(".", manifest_data)
        print("Starting discovery...")
        extractor.discover()
        extractor.save("data/extracted")
        print(f"Discovery complete. Found {len(extractor.folders)} folders and {len(extractor.files)} files.")
        print("Results saved to data/extracted/")
