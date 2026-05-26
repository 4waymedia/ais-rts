#!/usr/bin/env python3
# File: incremental_extractor.py
# Location: src/extractors/
# Description: Incremental extraction engine — detects changed files since the
#              last scan and only re-extracts those files. Uses git diff +
#              file hash comparison for fast, reliable change detection.
#
#              Separates files into: new, modified, deleted, renamed.
#              Deleted files matter because stale symbols, imports, routes,
#              and relationships must be cleaned from extracted JSON, Kùzu
#              projection, semantic summaries, and search indexes.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import json
import hashlib
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# ── Excluded directories (generated / dependency / build artifacts) ──────────
EXCLUDED_DIRS: Set[str] = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "node_modules",
    "dist",
    "build",
    "data",          # AIS-RTS own extracted data (not source)
    ".eggs",
    "*.egg-info",
}


def _is_excluded_path(path_parts: Tuple[str, ...]) -> bool:
    """Check if any part of a relative path matches an excluded directory."""
    for part in path_parts:
        if part in EXCLUDED_DIRS:
            return True
    return False


class IncrementalExtractor:
    """Detects files changed since the last extraction and tracks scan state."""

    SNAPSHOT_FILENAME = "incremental_snapshot.json"

    def __init__(self, data_root: str = "data"):
        self.data_root = Path(data_root)
        self.tracking_dir = self.data_root / "tracking"
        self.snapshot_path = self.tracking_dir / self.SNAPSHOT_FILENAME

    # ── File hashing ──────────────────────────────────────────────────────

    @staticmethod
    def _hash_file(filepath: Path) -> Optional[str]:
        """Generate SHA-256 hash of a file's content.

        Returns None on error (permission denied, missing, etc.) so the
        caller can distinguish "file not hashable" from "empty file".
        """
        try:
            hasher = hashlib.sha256()
            with open(filepath, "rb") as f:
                for chunk in iter(lambda: f.read(8192), b""):
                    hasher.update(chunk)
            return hasher.hexdigest()
        except (OSError, PermissionError, FileNotFoundError):
            return None

    # ── Snapshot persistence (with corruption protection) ──────────────────

    def _load_snapshot(self) -> Dict[str, Any]:
        """Load the last scan snapshot. Returns a safe default on any error."""
        if not self.snapshot_path.exists():
            return {"version": "1.0", "scans": [], "file_hashes": {}}

        try:
            with open(self.snapshot_path, encoding="utf-8") as f:
                data = json.load(f)
            # Basic structural validation
            if not isinstance(data, dict) or "file_hashes" not in data:
                raise ValueError("snapshot missing required 'file_hashes' key")
            return data
        except (OSError, json.JSONDecodeError, ValueError):
            # Rename corrupt file so the user can inspect it later
            corrupt_name = (
                self.snapshot_path.stem
                + ".corrupt."
                + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
                + ".json"
            )
            corrupt_path = self.snapshot_path.with_name(corrupt_name)
            try:
                shutil.move(str(self.snapshot_path), str(corrupt_path))
            except OSError:
                pass
            return {"version": "1.0", "scans": [], "file_hashes": {}}

    def _save_snapshot(self, snapshot: Dict[str, Any]) -> None:
        """Save the current scan snapshot. Writes atomically via a temp file."""
        self.tracking_dir.mkdir(parents=True, exist_ok=True)
        tmp_path = self.snapshot_path.with_suffix(self.snapshot_path.suffix + ".tmp")
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, indent=2)
        tmp_path.replace(self.snapshot_path)  # atomic on most OS

    # ── Git file detection (three modes: unstaged, staged, committed) ──────

    @staticmethod
    def _run_git(args: List[str]) -> List[str]:
        """Run a git command and return its stdout lines (empty list on failure)."""
        try:
            result = subprocess.run(
                ["git"] + args,
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode != 0:
                return []
            lines = [line.strip() for line in result.stdout.split("\n") if line.strip()]
            return lines
        except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
            return []

    def _get_git_unstaged_files(self) -> List[str]:
        """Files modified in the working tree but not yet staged.
        Equivalent to: git diff --name-only
        """
        return self._run_git(["diff", "--name-only"])

    def _get_git_staged_files(self) -> List[str]:
        """Files staged for commit (including newly added).
        Equivalent to: git diff --cached --name-only
        """
        return self._run_git(["diff", "--cached", "--name-only"])

    def _get_git_untracked_files(self) -> List[str]:
        """Untracked files that are not ignored.
        Equivalent to: git ls-files --others --exclude-standard
        """
        return self._run_git(["ls-files", "--others", "--exclude-standard"])

    def _get_git_committed_files(self, since_ref: str) -> List[str]:
        """Files changed in committed history since since_ref.

        Uses since_ref..HEAD so it survives shallow clones and single-commit
        repos (falls back to empty list if since_ref does not resolve).
        """
        try:
            # Verify since_ref resolves before trying to diff
            check = subprocess.run(
                ["git", "cat-file", "-t", since_ref],
                capture_output=True, text=True, timeout=5,
            )
            if check.returncode != 0:
                return []
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return []

        return self._run_git(["diff", "--name-only", f"{since_ref}..HEAD"])

    # ── Core change detection ─────────────────────────────────────────────

    def detect_changed_files(
        self,
        project_root: str = ".",
        use_git: bool = True,
        since_commit: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Detect which source files have changed since the last scan.

        Returns a dict with:
          - changed_files:    all affected files (union of new + modified + deleted)
          - new_files:        files present now but not in the snapshot
          - modified_files:   files whose hash changed since last snapshot
          - deleted_files:    files in the snapshot but no longer on disk
          - renamed_files:    detected via git rename tracking (if using git)
          - strategy:         "git_diff" | "hash_comparison" | "full_scan"
          - scan_needed:      whether re-extraction is required
          - requires_full_scan: True when strategy == "full_scan" (caller MUST
                                ignore changed_files and re-extract everything)
          - total_changed:    total number of changed files
          - skipped_files:    files that could not be hashed (permission, etc.)
          - timestamp:        ISO 8601 timestamp of the detection run
        """
        root = Path(project_root).resolve()
        snapshot = self._load_snapshot()
        old_hashes: Dict[str, str] = snapshot.get("file_hashes", {})

        new_files: List[str] = []
        modified_files: List[str] = []
        deleted_files: List[str] = []
        renamed_files: List[str] = []
        skipped_files: List[Dict[str, str]] = []
        strategy = "full_scan"

        # ── Strategy 1: Git (unstaged + staged + untracked + committed) ────
        if use_git:
            unstaged = set(self._get_git_unstaged_files())
            staged = set(self._get_git_staged_files())
            untracked = set(self._get_git_untracked_files())
            committed: Set[str] = set()
            if since_commit:
                committed = set(self._get_git_committed_files(since_commit))

            all_git_changed = sorted(unstaged | staged | untracked | committed)
            python_changed = [f for f in all_git_changed if f.endswith(".py")]

            # Determine change category for each file
            if python_changed:
                mod_new: List[str] = []
                mod_modified: List[str] = []
                mod_deleted: List[str] = []
                mod_renamed: List[str] = []

                # Detect renames via git
                if committed:
                    rename_lines = self._run_git(
                        ["diff", "--name-status", "--diff-filter=R", f"{since_commit}..HEAD"]
                    )
                    for line in rename_lines:
                        parts = line.split("\t")
                        if len(parts) >= 3:
                            old_path, new_path = parts[1], parts[2]
                            renamed_files.append(f"{old_path} -> {new_path}")

                for rel in python_changed:
                    full_path = root / rel
                    if not full_path.exists():
                        mod_deleted.append(rel)
                    elif old_hashes:
                        old_hash = old_hashes.get(rel)
                        if old_hash is None:
                            mod_new.append(rel)
                        else:
                            new_hash = self._hash_file(full_path)
                            if new_hash is None:
                                skipped_files.append({"path": rel, "reason": "hash_failed"})
                            elif new_hash != old_hash:
                                mod_modified.append(rel)
                    else:
                        # No previous snapshot — treat all as new
                        mod_new.append(rel)

                if mod_new or mod_modified or mod_deleted or mod_renamed:
                    new_files = sorted(mod_new)
                    modified_files = sorted(mod_modified)
                    deleted_files = sorted(mod_deleted)
                    strategy = "git_diff"
                else:
                    strategy = "git_diff"  # we used git, no changes found

        # ── Strategy 2: Hash comparison (fallback when git yields nothing) ──
        if strategy == "full_scan" and old_hashes:
            tracked_files = set(old_hashes.keys())

            # Collect current .py files (excluding build/generated directories)
            current_files: Set[str] = set()
            for fpath in root.rglob("*.py"):
                try:
                    rel_path = fpath.relative_to(root)
                except ValueError:
                    continue
                parts = rel_path.parts
                if _is_excluded_path(parts):
                    continue
                current_files.add(str(rel_path).replace("\\", "/"))

            # New files (on disk but not tracked)
            hash_new = sorted(current_files - tracked_files)
            # Deleted files (tracked but no longer on disk)
            hash_deleted = sorted(tracked_files - current_files)
            # Modified files (tracked and on disk, hash changed)
            hash_mod: List[str] = []
            for rel in sorted(current_files & tracked_files):
                fpath = root / rel
                new_hash = self._hash_file(fpath)
                if new_hash is None:
                    skipped_files.append({"path": rel, "reason": "hash_failed"})
                elif new_hash != old_hashes[rel]:
                    hash_mod.append(rel)

            if hash_new or hash_mod or hash_deleted:
                new_files = hash_new
                modified_files = hash_mod
                deleted_files = hash_deleted
                strategy = "hash_comparison"

        # ── Assemble result ───────────────────────────────────────────────
        all_changed = sorted(set(new_files + modified_files + deleted_files + renamed_files))
        requires_full_scan = strategy == "full_scan"

        return {
            "changed_files": all_changed,
            "new_files": new_files,
            "modified_files": modified_files,
            "deleted_files": deleted_files,
            "renamed_files": renamed_files,
            "strategy": strategy,
            "scan_needed": len(all_changed) > 0 or requires_full_scan,
            "requires_full_scan": requires_full_scan,
            "total_changed": len(all_changed),
            "skipped_files": skipped_files,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    # ── Snapshot management ───────────────────────────────────────────────

    def update_snapshot(self, project_root: str = ".") -> Dict[str, Any]:
        """Update the file hash snapshot after a successful scan.

        Only tracks .py files outside excluded directories.
        Returns the updated snapshot dict.
        """
        root = Path(project_root).resolve()
        snapshot = self._load_snapshot()

        new_hashes: Dict[str, str] = {}
        skipped_count = 0
        for fpath in root.rglob("*.py"):
            try:
                rel = str(fpath.relative_to(root)).replace("\\", "/")
            except ValueError:
                continue
            if _is_excluded_path(Path(rel).parts):
                continue
            fhash = self._hash_file(fpath)
            if fhash is not None:
                new_hashes[rel] = fhash
            else:
                skipped_count += 1

        snapshot["file_hashes"] = new_hashes
        snapshot["scans"].append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "files_tracked": len(new_hashes),
            "files_skipped": skipped_count,
            "python_version": sys.version.split()[0],
        })

        # Keep last 50 scans
        if len(snapshot["scans"]) > 50:
            snapshot["scans"] = snapshot["scans"][-50:]

        self._save_snapshot(snapshot)
        return snapshot

    def get_scan_history(self) -> List[Dict[str, Any]]:
        """Get the scan history from the snapshot."""
        snapshot = self._load_snapshot()
        return snapshot.get("scans", [])

    def get_file_hashes(self) -> Dict[str, str]:
        """Get the current file hash map."""
        snapshot = self._load_snapshot()
        return snapshot.get("file_hashes", {})

    def clear_snapshot(self) -> None:
        """Clear the incremental snapshot, forcing a full re-scan next time."""
        if self.snapshot_path.exists():
            self.snapshot_path.unlink()


# ── CLI ─────────────────────────────────────────────────────────────────────

def cmd_incremental_status(args) -> None:
    """CLI: Show incremental extraction status."""
    extractor = IncrementalExtractor(args.data_root)
    history = extractor.get_scan_history()
    hashes = extractor.get_file_hashes()

    print("📊 Incremental Extraction Status")
    print("=" * 50)
    print(f"  Tracked files: {len(hashes)}")
    print(f"  Previous scans: {len(history)}")

    if history:
        last = history[-1]
        print(f"  Last scan: {last['timestamp'][:19]}")
        print(f"  Files in last scan: {last['files_tracked']}")
        if last.get("files_skipped"):
            print(f"  Files skipped: {last['files_skipped']}")

    # Detect current changes
    changes = extractor.detect_changed_files(args.project_root)
    print(f"\n  Current change detection:")
    print(f"    Strategy: {changes['strategy']}")
    print(f"    Full scan needed: {changes['requires_full_scan']}")
    print(f"    New files: {len(changes['new_files'])}")
    print(f"    Modified files: {len(changes['modified_files'])}")
    print(f"    Deleted files: {len(changes['deleted_files'])}")
    if changes["renamed_files"]:
        print(f"    Renamed files: {len(changes['renamed_files'])}")
    if changes["skipped_files"]:
        print(f"    Skipped (unreadable): {len(changes['skipped_files'])}")

    for label, file_list in [
        ("New", changes["new_files"]),
        ("Modified", changes["modified_files"]),
        ("Deleted", changes["deleted_files"]),
        ("Renamed", changes["renamed_files"]),
    ]:
        if file_list[:10]:
            for f in file_list[:10]:
                print(f"      [{label}] {f}")
            if len(file_list) > 10:
                print(f"      ... and {len(file_list) - 10} more")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="AIS-RTS Incremental Extraction")
    parser.add_argument("--data-root", default="data", help="Data directory")
    parser.add_argument("--project-root", default=".", help="Project root")
    parser.add_argument("--status", action="store_true", help="Show incremental status")
    parser.add_argument("--clear", action="store_true", help="Clear snapshot (force full re-scan)")
    parser.add_argument("--update", action="store_true", help="Update snapshot after scan")
    parser.add_argument("--since", default=None, help="Git ref to compare against (e.g. HEAD~3, origin/main)")

    args = parser.parse_args()
    extractor = IncrementalExtractor(args.data_root)

    if args.clear:
        extractor.clear_snapshot()
        print("✅ Snapshot cleared. Next scan will be a full scan.")

    if args.status:
        cmd_incremental_status(args)

    if args.update:
        snapshot = extractor.update_snapshot(args.project_root)
        last = snapshot["scans"][-1]
        msg = f"✅ Snapshot updated: {last['files_tracked']} files tracked"
        if last.get("files_skipped"):
            msg += f", {last['files_skipped']} skipped"
        print(msg)

    if not any([args.clear, args.status, args.update]):
        # Default: show change detection
        changes = extractor.detect_changed_files(args.project_root, since_commit=args.since)
        print(json.dumps(changes, indent=2))