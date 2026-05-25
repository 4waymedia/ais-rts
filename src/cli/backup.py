#!/usr/bin/env python3
# File: backup.py
# Location: src/cli/
# Description: AIS-RTS backup and recovery — creates timestamped snapshots
#              of Kùzu graph database, canonical JSON records, and project
#              config. Supports backup, list, and restore operations.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM

import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional


PROJECT_ROOT = Path(__file__).parent.parent.parent
BACKUP_DIR = PROJECT_ROOT / "data" / "backups"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def create_backup(label: str = "") -> Dict[str, Any]:
    """Create a timestamped backup of the graph database and canonical data.

    Args:
        label: Optional human-readable label for the backup

    Returns:
        dict with backup metadata
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_name = f"backup_{timestamp}"
    if label:
        backup_name += f"_{label.replace(' ', '_')}"

    backup_path = BACKUP_DIR / backup_name
    backup_path.mkdir(parents=True, exist_ok=True)

    # Copy graph database
    graph_src = PROJECT_ROOT / "data" / "graph" / "ais_rts.kuzudb"
    graph_dst = backup_path / "graph"
    if graph_src.exists():
        if graph_src.is_dir():
            shutil.copytree(graph_src, graph_dst)
        else:
            graph_dst.mkdir(parents=True, exist_ok=True)
            shutil.copy2(graph_src, graph_dst / "ais_rts.kuzudb")

    # Copy extracted JSON records
    extracted_src = PROJECT_ROOT / "data" / "extracted"
    extracted_dst = backup_path / "extracted"
    if extracted_src.exists():
        shutil.copytree(extracted_src, extracted_dst)

    # Copy semantic data
    semantic_src = PROJECT_ROOT / "data" / "semantic"
    semantic_dst = backup_path / "semantic"
    if semantic_src.exists():
        shutil.copytree(semantic_src, semantic_dst)

    # Write backup metadata
    metadata = {
        "backup_name": backup_name,
        "timestamp": timestamp,
        "label": label,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "contents": {
            "graph": graph_src.exists(),
            "extracted": extracted_src.exists(),
            "semantic": semantic_src.exists(),
        },
    }

    with open(backup_path / "backup_metadata.json", "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2)

    return metadata


def list_backups() -> List[Dict[str, Any]]:
    """List all available backups with metadata."""
    backups = []
    for d in sorted(BACKUP_DIR.iterdir(), reverse=True):
        if d.is_dir():
            meta_path = d / "backup_metadata.json"
            if meta_path.exists():
                with open(meta_path, encoding="utf-8") as f:
                    metadata = json.load(f)
                # Calculate size
                total_size = sum(
                    f.stat().st_size for f in d.rglob("*") if f.is_file()
                )
                metadata["size_bytes"] = total_size
                backups.append(metadata)
    return backups


def restore_backup(backup_name: str, force: bool = False) -> Dict[str, Any]:
    """Restore a backup by name.

    Args:
        backup_name: Name of backup to restore (from list_backups)
        force: Overwrite existing data without confirmation

    Returns:
        dict with restore result
    """
    backup_path = BACKUP_DIR / backup_name
    if not backup_path.exists():
        return {"error": f"Backup not found: {backup_name}", "success": False}

    result = {"success": True, "restored": []}

    # Restore graph
    graph_src = backup_path / "graph"
    graph_dst = PROJECT_ROOT / "data" / "graph"
    if graph_src.exists():
        if graph_dst.exists() and not force:
            result["warning"] = "Graph database exists. Use --force to overwrite."
            return result
        if graph_dst.exists():
            shutil.rmtree(graph_dst)
        graph_dst.mkdir(parents=True, exist_ok=True)
        for item in graph_src.iterdir():
            target = graph_dst / item.name
            if item.is_dir():
                shutil.copytree(item, target)
            else:
                shutil.copy2(item, target)
        result["restored"].append("graph")

    # Restore extracted data
    extracted_src = backup_path / "extracted"
    extracted_dst = PROJECT_ROOT / "data" / "extracted"
    if extracted_src.exists():
        if extracted_dst.exists():
            shutil.rmtree(extracted_dst)
        shutil.copytree(extracted_src, extracted_dst)
        result["restored"].append("extracted")

    # Restore semantic data
    semantic_src = backup_path / "semantic"
    semantic_dst = PROJECT_ROOT / "data" / "semantic"
    if semantic_src.exists():
        if semantic_dst.exists():
            shutil.rmtree(semantic_dst)
        shutil.copytree(semantic_src, semantic_dst)
        result["restored"].append("semantic")

    return result


def delete_backup(backup_name: str) -> bool:
    """Delete a specific backup."""
    backup_path = BACKUP_DIR / backup_name
    if backup_path.exists():
        shutil.rmtree(backup_path)
        return True
    return False


def format_size(bytes_val: int) -> str:
    """Format bytes to human readable."""
    for unit in ["B", "KB", "MB", "GB"]:
        if bytes_val < 1024:
            return f"{bytes_val:.1f} {unit}"
        bytes_val /= 1024
    return f"{bytes_val:.1f} TB"


# ── CLI ────────────────────────────────────────────────────────────────────

def main():
    import argparse

    parser = argparse.ArgumentParser(description="AIS-RTS Backup and Recovery")
    subparsers = parser.add_subparsers(dest="command")

    p_create = subparsers.add_parser("create", help="Create a new backup")
    p_create.add_argument("--label", "-l", type=str, default="", help="Backup label")
    p_create.set_defaults(func=cmd_create)

    p_list = subparsers.add_parser("list", help="List available backups")
    p_list.set_defaults(func=cmd_list)

    p_restore = subparsers.add_parser("restore", help="Restore from a backup")
    p_restore.add_argument("backup_name", help="Name of backup to restore")
    p_restore.add_argument("--force", "-f", action="store_true", help="Overwrite existing data")
    p_restore.set_defaults(func=cmd_restore)

    p_delete = subparsers.add_parser("delete", help="Delete a backup")
    p_delete.add_argument("backup_name", help="Name of backup to delete")
    p_delete.set_defaults(func=cmd_delete)

    args = parser.parse_args()
    if args.command is None:
        parser.print_help()
        return
    args.func(args)


def cmd_create(args):
    metadata = create_backup(args.label)
    print(f"✅ Backup created: {metadata['backup_name']}")
    print(f"   Graph: {'✅' if metadata['contents']['graph'] else '❌'}")
    print(f"   Extracted: {'✅' if metadata['contents']['extracted'] else '❌'}")
    print(f"   Semantic: {'✅' if metadata['contents']['semantic'] else '❌'}")
    print(f"   Location: data/backups/{metadata['backup_name']}")


def cmd_list(args):
    backups = list_backups()
    if not backups:
        print("No backups found.")
        print("  Run: ais-rts backup create")
        return

    print(f"📦 Available Backups ({len(backups)})")
    print("=" * 60)
    for b in backups:
        print(f"  {b['backup_name']}")
        size = b.get("size_bytes", 0)
        print(f"    Size: {format_size(size)}  Graph: {'✅' if b['contents']['graph'] else '❌'}  "
              f"Extracted: {'✅' if b['contents']['extracted'] else '❌'}")
        if b.get("label"):
            print(f"    Label: {b['label']}")
        print()


def cmd_restore(args):
    result = restore_backup(args.backup_name, args.force)
    if result.get("error"):
        print(f"❌ {result['error']}")
    elif result.get("warning"):
        print(f"⚠ {result['warning']}")
    else:
        print(f"✅ Restored: {', '.join(result['restored'])}")
        print(f"   From: {args.backup_name}")


def cmd_delete(args):
    if delete_backup(args.backup_name):
        print(f"✅ Deleted: {args.backup_name}")
    else:
        print(f"❌ Backup not found: {args.backup_name}")


if __name__ == "__main__":
    main()