# -*- coding: utf-8 -*-
"""
Snapshot testing utilities for deterministic output verification.
"""

import json
import hashlib
import os
from pathlib import Path
from typing import Any, Dict, List, Optional


class SnapshotManager:
    """Manage deterministic snapshots for test output."""

    def __init__(self, snapshot_dir: str = None):
        self.snapshot_dir = Path(snapshot_dir) if snapshot_dir else Path(__file__).parent.parent / "snapshots"
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)

    def create_snapshot(self, name: str, data: Any, phase: str = None) -> str:
        """
        Create a deterministic snapshot of data.
        
        Args:
            name: Snapshot name
            data: Data to snapshot
            phase: Phase identifier for organization
            
        Returns:
            Path to snapshot file
        """
        if phase:
            phase_dir = self.snapshot_dir / phase
            phase_dir.mkdir(parents=True, exist_ok=True)
        else:
            phase_dir = self.snapshot_dir
            
        # Normalize data for deterministic hashing
        normalized = self._normalize_data(data)
        data_hash = hashlib.sha256(json.dumps(normalized, sort_keys=True).encode()).hexdigest()[:12]
        
        snapshot_file = phase_dir / f"{name}_{data_hash}.json"
        
        with open(snapshot_file, "w", encoding="utf-8") as f:
            json.dump(normalized, f, indent=2, sort_keys=True)
            
        return str(snapshot_file)

    def _normalize_data(self, data: Any) -> Any:
        """Normalize data for deterministic snapshot creation."""
        if isinstance(data, dict):
            return {k: self._normalize_data(v) for k, v in sorted(data.items())}
        elif isinstance(data, list):
            return [self._normalize_data(item) for item in data]
        elif isinstance(data, set):
            return sorted(data)
        elif isinstance(data, str):
            return data.strip()
        else:
            return data

    def load_snapshot(self, name: str, phase: str = None) -> Optional[Dict[str, Any]]:
        """Load a snapshot by name."""
        if phase:
            phase_dir = self.snapshot_dir / phase
        else:
            phase_dir = self.snapshot_dir
            
        snapshots = list(phase_dir.glob(f"{name}_*.json"))
        if not snapshots:
            return None
            
        # Return the most recent snapshot
        latest = max(snapshots, key=lambda p: p.stat().st_mtime)
        with open(latest, "r", encoding="utf-8") as f:
            return json.load(f)