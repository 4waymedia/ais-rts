import json
print("DEBUG: Script starting...")
import os
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List

class ProjectManifestExtractor:
    """
    Extracts and saves the project manifest for AIS-RTS.
    """

    def __init__(self, project_root: str):
        self.project_root = Path(project_root).resolve()
        self.manifest_path = self.project_root / "data" / "extracted" / "project_manifest.json"

    def extract(self, 
                project_name: str, 
                primary_language: str = "python",
                included_paths: List[str] = None,
                excluded_paths: List[str] = None,
                scan_version: str = "1.0.0") -> Dict[str, Any]:
        """
        Generates the project manifest dictionary.
        """
        
        # Default included paths if none provided (everything under root)
        if included_paths is None:
            included_paths = ["."]

        # Normalize paths
        included_paths = [os.path.normpath(p) for p in included_paths]
        excluded_paths = [os.path.normpath(p) for p in (excluded_paths or [])]

        manifest = {
            "project_name": project_name,
            "root_path": str(self.project_root),
            "primary_language": primary_language,
            "included_paths": included_paths,
            "excluded_paths": excluded_paths,
            "scan_timestamp": datetime.utcnow().isoformat() + "Z",
            "scan_version": scan_version
        }

        self._save_manifest(manifest)
        return manifest

    def _save_manifest(self, manifest: Dict[str, Any]) -> None:
        """Saves the manifest to the canonical JSON location."""
        self.manifest_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)

if __name__ == "__main__":
    # Simple test/demo execution
    extractor = ProjectManifestExtractor(".")
    manifest = extractor.extract(
        project_name="ais-rts",
        excluded_paths=["venv", ".git", "__pycache__", "data"]
    )
    print(f"Manifest generated at: {extractor.manifest_path}")
    print(json.dumps(manifest, indent=2))