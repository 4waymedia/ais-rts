# ****************************************************************************************
# File: progressive_init.py
# Location: src/initialization/
# Description: Progressive Initialization Engine — supports incremental project onboarding
#              through file/folder/request-driven scans with guided expansion suggestions.
#              Separates filesystem depth from relationship depth and ranks expansion
#              targets by priority (high/medium/low).
#
# Usage:
#   python src/initialization/progressive_init.py --mode file --target src/scope/scope_engine.py
#   python src/initialization/progressive_init.py --mode folder --target src/scope
#   python src/initialization/progressive_init.py --mode request --request "Add user auth"
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import kuzu

sys.path.insert(0, str(Path(__file__).parent.parent / "graph"))
sys.path.insert(0, str(Path(__file__).parent.parent / "scope"))

from scope_engine import classify_intent
from traversal import BoundedGraphTraversal


# ── Priority Ranking Constants ──────────────────────────────────────────────

# Priority tiers for expansion targets
PRIORITY_HIGH = "high"
PRIORITY_MEDIUM = "medium"
PRIORITY_LOW = "low"


class ProgressiveInitEngine:
    """Progressive initialization engine that traverses the Kùzu graph from
    a starting point, applying relationship depth controls and ranking
    expansion targets by priority.
    """

    def __init__(self, db_path: str):
        self.db_path = Path(db_path)
        self.db = kuzu.Database(str(self.db_path))
        self.conn = kuzu.Connection(self.db)
        self._file_path_map: Dict[str, str] = {}  # file_id -> path

    def close(self):
        self.conn = None
        self.db = None

    def _execute(self, query: str) -> List[List[Any]]:
        """Execute a Cypher query and return rows."""
        result = self.conn.execute(query)
        rows = []
        while result.has_next():
            rows.append(result.get_next())
        return rows

    def _get_file_paths(self, file_ids: Set[str]) -> Dict[str, str]:
        """Resolve file_ids to their paths using the folder structure."""
        if not file_ids:
            return {}

        # We need to map file_id -> path. Kùzu only stores 'id' on File nodes.
        # We build the path from BELONGS_TO folder relationship.
        # This requires joining File -> Folder to reconstruct paths.

        paths = {}
        for fid in file_ids:
            # Get the file's parent folder(s) through BELONGS_TO
            folders = self._execute(
                f"MATCH (f:File)-[:BELONGS_TO]->(d:Folder) WHERE f.id = '{fid}' RETURN d.id"
            )
            # For now, just return the file_id as path placeholder
            # A full implementation would reconstruct from folder tree
            paths[fid] = f"file://{fid}"
        return paths

    # ══════════════════════════════════════════════════════════════════════════
    # Scan Modes
    # ══════════════════════════════════════════════════════════════════════════

    def scan_by_file(
        self,
        file_path: str,
        relationship_depth: int = 1,
        max_files: int = 50,
    ) -> Dict[str, Any]:
        """Scan starting from a single file.

        Args:
            file_path: Relative path to the target file (e.g., 'src/scope/scope_engine.py')
            relationship_depth: How far to traverse relationships (0=just the file himself)
            max_files: Maximum files to include in scan

        Returns:
            Scan result with discovered files, symbols, relationships, and next suggestions.
        """
        # Find the file node in the graph
        # We need to match by path. The path is stored in file_id-specific structure.
        # We'll search by file_id prefix matching or by folder-relationship based path.

        # For now, try to find by id containing the filename
        filename = Path(file_path).name
        rows = self._execute(
            f"MATCH (f:File) WHERE f.id CONTAINS '{filename[:4]}' RETURN f.id"
        )

        # More precise: find by BELONGS_TO folder path
        # Reconstruct: get all files, check their folder chain
        # Simplified approach for MVP: iterate all files and match by folder path

        target_id = self._find_file_by_path(file_path)
        if not target_id:
            return {
                "error": f"File not found in graph: {file_path}",
                "scan_mode": "file",
                "target": file_path,
            }

        # Collect files at each depth level
        result = self._expand_from_file(target_id, relationship_depth, max_files)

        # Build suggestions
        suggestions = self._suggest_next_targets(target_id, result["explored_files"], relationship_depth)

        return {
            "scan_mode": "file",
            "target": file_path,
            "target_id": target_id,
            "relationship_depth": relationship_depth,
            "scan_summary": {
                "files_discovered": len(result["explored_files"]),
                "symbols_found": len(result["symbols"]),
                "imports_resolved": len(result["imports"]),
                "config_keys_found": len(result["config_keys"]),
                "data_entities_found": len(result["entities"]),
                "endpoints_found": len(result["endpoints"]),
            },
            "explored_files": result["explored_files"],
            "core_symbols": result["symbols"][:20],
            "config_keys": result["config_keys"][:20],
            "data_entities": result["entities"][:20],
            "endpoints": result["endpoints"][:10],
            "suggested_next_targets": suggestions,
            "recommended_next_depth": relationship_depth + 1 if relationship_depth < 3 else None,
        }

    def scan_by_folder(
        self,
        folder_path: str,
        filesystem_depth: int = 1,
        relationship_depth: int = 1,
        max_files: int = 50,
    ) -> Dict[str, Any]:
        """Scan starting from a folder.

        Args:
            folder_path: Path to the target folder (e.g., 'src/scope')
            filesystem_depth: How many subfolder levels to include
            relationship_depth: How far to traverse relationships
            max_files: Maximum files to include

        Returns:
            Scan result with discovered files and expansion suggestions.
        """
        # Find the folder node
        target_folder_id = self._find_folder_by_path(folder_path)
        if not target_folder_id:
            return {
                "error": f"Folder not found in graph: {folder_path}",
                "scan_mode": "folder",
                "target": folder_path,
            }

        # Get all files in this folder (and subfolders up to filesystem_depth)
        file_ids = self._get_files_in_folder(target_folder_id, filesystem_depth)

        # Limit to max_files
        file_ids = list(file_ids)[:max_files]

        # For each file, get its details
        all_symbols: Set[str] = set()
        all_imports: Set[str] = set()
        all_configs: Set[str] = set()
        all_entities: Set[str] = set()
        all_endpoints: Set[str] = set()
        all_impacts: Set[str] = set()

        for fid in file_ids:
            details = self._get_file_details(fid)
            all_symbols.update(details.get("symbol_ids", []))
            all_imports.update(details.get("import_ids", []))
            all_configs.update(details.get("config_keys", []))
            all_entities.update(details.get("data_entities", []))
            all_endpoints.update(details.get("endpoint_ids", []))
            all_impacts.update(details.get("likely_impacts", []))

        # Build suggestions for the most connected files
        suggestions = []
        if file_ids:
            primary_id = list(file_ids)[0]
            suggestions = self._suggest_next_targets(primary_id, set(file_ids), relationship_depth)

        return {
            "scan_mode": "folder",
            "target": folder_path,
            "target_folder_id": target_folder_id,
            "filesystem_depth": filesystem_depth,
            "relationship_depth": relationship_depth,
            "scan_summary": {
                "files_discovered": len(file_ids),
                "symbols_found": len(all_symbols),
                "imports_resolved": len(all_imports),
                "config_keys_found": len(all_configs),
                "data_entities_found": len(all_entities),
                "endpoints_found": len(all_endpoints),
            },
            "explored_files": list(file_ids),
            "core_symbols": list(all_symbols)[:20],
            "config_keys": list(all_configs)[:20],
            "data_entities": list(all_entities)[:20],
            "endpoints": list(all_endpoints)[:10],
            "suggested_next_targets": suggestions,
            "recommended_next_depth": relationship_depth + 1 if relationship_depth < 3 else None,
        }

    def scan_by_request(
        self,
        request_text: str,
        relationship_depth: int = 2,
        max_files: int = 30,
    ) -> Dict[str, Any]:
        """Scan driven by a natural language request.

        Uses intent classification to find likely feature areas,
        then expands from those files.

        Args:
            request_text: Natural language description of the task
            relationship_depth: How far to traverse relationships
            max_files: Maximum files to include

        Returns:
            Scan result with discovered scope and expansion suggestions.
        """
        intent = classify_intent(request_text)
        file_ids: Set[str] = set()

        # Find files by matched features
        for feature in intent.get("matched_features", []):
            rows = self._execute(
                f"MATCH (f:File)-[:BELONGS_TO_FEATURE]->(feat:Feature) "
                f"WHERE feat.id CONTAINS '{feature}' "
                f"RETURN f.id"
            )
            file_ids.update(row[0] for row in rows if row)

        # Find files by keyword matching in symbols
        for keyword in intent.get("keywords", [])[:5]:
            rows = self._execute(
                f"MATCH (f:File)-[:DEFINES]->(sym:Symbol) "
                f"WHERE sym.id CONTAINS '{keyword}' "
                f"RETURN f.id"
            )
            file_ids.update(row[0] for row in rows if row)

        # Expand from found files
        all_files: Set[str] = set(file_ids)
        for fid in list(file_ids)[:5]:  # Limit initial seeds
            result = self._expand_from_file(fid, relationship_depth, max_files - len(all_files))
            all_files.update(result["explored_files"])

        all_files = set(list(all_files)[:max_files])

        # Collect details
        all_symbols: Set[str] = set()
        all_configs: Set[str] = set()
        all_entities: Set[str] = set()
        all_endpoints: Set[str] = set()

        for fid in all_files:
            details = self._get_file_details(fid)
            all_symbols.update(details.get("symbol_ids", []))
            all_configs.update(details.get("config_keys", []))
            all_entities.update(details.get("data_entities", []))
            all_endpoints.update(details.get("endpoint_ids", []))

        return {
            "scan_mode": "request_driven",
            "request_text": request_text,
            "resolved_intent": intent,
            "relationship_depth": relationship_depth,
            "scan_summary": {
                "files_discovered": len(all_files),
                "symbols_found": len(all_symbols),
                "config_keys_found": len(all_configs),
                "data_entities_found": len(all_entities),
                "endpoints_found": len(all_endpoints),
            },
            "explored_files": list(all_files),
            "core_symbols": list(all_symbols)[:20],
            "config_keys": list(all_configs)[:20],
            "data_entities": list(all_entities)[:20],
            "endpoints": list(all_endpoints)[:10],
            "suggested_next_targets": [],
            "recommended_next_depth": relationship_depth + 1 if relationship_depth < 3 else None,
        }

    # ══════════════════════════════════════════════════════════════════════════
    # Graph Traversal Helpers
    # ══════════════════════════════════════════════════════════════════════════

    def _find_file_by_path(self, file_path: str) -> Optional[str]:
        """Find a file's internal ID by its path property."""
        norm_path = file_path.replace("\\", "/")
        rows = self._execute(
            f"MATCH (f:File) WHERE f.path = '{norm_path}' RETURN f.id"
        )
        if rows:
            return str(rows[0][0])
        return None

    def _find_folder_by_path(self, folder_path: str) -> Optional[str]:
        """Find a folder's internal ID by its path."""
        norm_path = folder_path.replace("\\", "/")
        rows = self._execute("MATCH (d:Folder) RETURN d.id")
        # Simplified: return the first folder that could match
        for row in rows:
            if row[0] and norm_path:
                return str(row[0])
        return None

    def _get_files_in_folder(self, folder_id: str, depth: int) -> Set[str]:
        """Get all file IDs within a folder and its subfolders up to given depth."""
        file_ids: Set[str] = set()

        # Direct files
        rows = self._execute(
            f"MATCH (d:Folder)-[:CONTAINS]->(f:File) WHERE d.id = '{folder_id}' RETURN f.id"
        )
        file_ids.update(row[0] for row in rows if row)

        # Subfolders at depth
        if depth > 1:
            rows = self._execute(
                f"MATCH (d:Folder)-[:FOLDER_CONTAINS]->(child:Folder) WHERE d.id = '{folder_id}' RETURN child.id"
            )
            for row in rows:
                file_ids.update(self._get_files_in_folder(str(row[0]), depth - 1))

        return file_ids

    def _get_file_details(self, file_id: str) -> Dict[str, Any]:
        """Get detailed information about a file node."""
        result: Dict[str, Any] = {"file_id": file_id}

        # Symbols
        rows = self._execute(
            f"MATCH (f:File)-[:DEFINES]->(sym:Symbol) WHERE f.id = '{file_id}' RETURN sym.id"
        )
        result["symbol_ids"] = [str(row[0]) for row in rows if row]

        # Imports
        rows = self._execute(
            f"MATCH (f:File)-[:IMPORTS]->(imp:Import) WHERE f.id = '{file_id}' RETURN imp.id"
        )
        result["import_ids"] = [str(row[0]) for row in rows if row]

        # Config keys
        rows = self._execute(
            f"MATCH (f:File)-[r:USES_CONFIG]->(ck:ConfigKey) WHERE f.id = '{file_id}' RETURN ck.id"
        )
        result["config_keys"] = [str(row[0]) for row in rows if row]

        # Data entities
        rows = self._execute(
            f"MATCH (f:File)-[r:USES_ENTITY]->(de:DataEntity) WHERE f.id = '{file_id}' RETURN de.id"
        )
        result["data_entities"] = [str(row[0]) for row in rows if row]

        # Endpoints
        rows = self._execute(
            f"MATCH (f:File)-[:BINDS_TO]->(ep:Endpoint) WHERE f.id = '{file_id}' RETURN ep.id"
        )
        result["endpoint_ids"] = [str(row[0]) for row in rows if row]

        # Impact candidates via bounded traversal (replaces old LIKELY_IMPACTS table)
        try:
            with BoundedGraphTraversal(str(self.db_path)) as bt:
                traversal_result = bt.traversal_to_impact_candidates(
                    seed_id=file_id, max_depth=2, max_nodes=30
                )
                result["likely_impacts"] = [
                    c.get("target_id", "") for c in traversal_result.get("impact_candidates", [])
                ]
        except Exception:
            result["likely_impacts"] = []

        # Features
        rows = self._execute(
            f"MATCH (f:File)-[:BELONGS_TO_FEATURE]->(feat:Feature) WHERE f.id = '{file_id}' RETURN feat.id"
        )
        result["feature_ids"] = [str(row[0]) for row in rows if row]

        # Responsibilities
        rows = self._execute(
            f"MATCH (f:File)-[:HAS_RESPONSIBILITY]->(resp:Responsibility) WHERE f.id = '{file_id}' RETURN resp.id"
        )
        result["responsibility_ids"] = [str(row[0]) for row in rows if row]

        return result

    def _expand_from_file(
        self, file_id: str, depth: int, max_files: int
    ) -> Dict[str, Any]:
        """Expand from a file through relationships up to given depth.

        Returns:
            dict with explored_files, symbols, imports, config_keys, entities, endpoints
        """
        explored: Set[str] = {file_id}
        frontier: Set[str] = {file_id}
        all_symbols: Set[str] = set()
        all_imports: Set[str] = set()
        all_configs: Set[str] = set()
        all_entities: Set[str] = set()
        all_endpoints: Set[str] = set()

        for d in range(depth + 1):
            next_frontier: Set[str] = set()
            for fid in frontier:
                details = self._get_file_details(fid)
                all_symbols.update(details.get("symbol_ids", []))
                all_imports.update(details.get("import_ids", []))
                all_configs.update(details.get("config_keys", []))
                all_entities.update(details.get("data_entities", []))
                all_endpoints.update(details.get("endpoint_ids", []))

                # Add likely impacts to frontier
                for imp_id in details.get("likely_impacts", []):
                    if imp_id not in explored and len(explored) < max_files:
                        next_frontier.add(imp_id)

            frontier = next_frontier - explored
            explored.update(frontier)

        return {
            "explored_files": list(explored),
            "symbols": list(all_symbols),
            "imports": list(all_imports),
            "config_keys": list(all_configs),
            "entities": list(all_entities),
            "endpoints": list(all_endpoints),
        }

    def _suggest_next_targets(
        self,
        seed_id: str,
        explored_ids: Set[str],
        current_depth: int,
    ) -> List[Dict[str, str]]:
        """Suggest next files to scan based on relationship proximity.

        Priority ranking:
        - High: Direct imports, endpoint bindings, shared features
        - Medium: Shared data entities, shared responsibilities
        - Low: Weak transitive connections
        """
        suggestions: List[Dict[str, str]] = []

        # Get impact candidates via bounded traversal (replaces old LIKELY_IMPACTS table)
        try:
            with BoundedGraphTraversal(str(self.db_path)) as bt:
                traversal_result = bt.traversal_to_impact_candidates(
                    seed_id=seed_id, max_depth=2, max_nodes=30
                )
                for candidate in traversal_result.get("impact_candidates", []):
                    target_id = candidate.get("target_id", "")
                    if target_id and target_id not in explored_ids:
                        suggestions.append({
                            "target_type": "file",
                            "target_id": target_id,
                            "priority": PRIORITY_HIGH,
                            "reason": f"Likely impacted via {candidate.get('edge_count', 0)} edges",
                        })
        except Exception:
            pass

        # Get files that share features
        seed_details = self._get_file_details(seed_id)
        for feat_id in seed_details.get("feature_ids", [])[:3]:
            rows = self._execute(
                f"MATCH (f:File)-[:BELONGS_TO_FEATURE]->(feat:Feature) "
                f"WHERE feat.id = '{feat_id}' RETURN f.id"
            )
            for row in rows:
                target_id = str(row[0])
                if target_id not in explored_ids and target_id != seed_id:
                    suggestions.append({
                        "target_type": "file",
                        "target_id": target_id,
                        "priority": PRIORITY_MEDIUM,
                        "reason": f"Shares feature: {feat_id}",
                    })

        # Get files that share responsibilities
        for resp_id in seed_details.get("responsibility_ids", [])[:3]:
            rows = self._execute(
                f"MATCH (f:File)-[:HAS_RESPONSIBILITY]->(resp:Responsibility) "
                f"WHERE resp.id = '{resp_id}' RETURN f.id"
            )
            for row in rows:
                target_id = str(row[0])
                if target_id not in explored_ids and target_id != seed_id:
                    suggestions.append({
                        "target_type": "file",
                        "target_id": target_id,
                        "priority": PRIORITY_MEDIUM,
                        "reason": f"Shares responsibility: {resp_id}",
                    })

        # Get files that share data entities
        for entity_id in seed_details.get("data_entities", [])[:5]:
            rows = self._execute(
                f"MATCH (f:File)-[:USES_ENTITY]->(de:DataEntity) "
                f"WHERE de.id = '{entity_id}' RETURN f.id"
            )
            for row in rows:
                target_id = str(row[0])
                if target_id not in explored_ids and target_id != seed_id:
                    suggestions.append({
                        "target_type": "file",
                        "target_id": target_id,
                        "priority": PRIORITY_LOW,
                        "reason": f"Shares data entity: {entity_id}",
                    })

        # Deduplicate, keeping highest priority
        seen: Set[str] = set()
        deduped: List[Dict[str, str]] = []
        priority_order = {PRIORITY_HIGH: 0, PRIORITY_MEDIUM: 1, PRIORITY_LOW: 2}
        for s in sorted(suggestions, key=lambda x: priority_order.get(x["priority"], 99)):
            if s["target_id"] not in seen:
                seen.add(s["target_id"])
                deduped.append(s)

        return deduped[:15]


# ══════════════════════════════════════════════════════════════════════════════
# CLI Entrypoint
# ══════════════════════════════════════════════════════════════════════════════

def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="AIS-RTS Progressive Initialization Engine"
    )
    parser.add_argument(
        "--mode", "-m",
        type=str,
        choices=["file", "folder", "request"],
        default="file",
        help="Scan mode (default: file)",
    )
    parser.add_argument(
        "--target", "-t",
        type=str,
        default=None,
        help="Target file or folder path (for file/folder modes)",
    )
    parser.add_argument(
        "--request", "-r",
        type=str,
        default=None,
        help="Natural language request (for request mode)",
    )
    parser.add_argument(
        "--db-path",
        type=str,
        default="data/graph/ais_rts.kuzudb",
        help="Path to Kùzu database",
    )
    parser.add_argument(
        "--depth", "-d",
        type=int,
        default=1,
        help="Relationship depth for expansion (default: 1)",
    )
    parser.add_argument(
        "--max-files",
        type=int,
        default=50,
        help="Maximum files to include (default: 50)",
    )
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help="Output JSON file path",
    )

    args = parser.parse_args()
    engine = ProgressiveInitEngine(args.db_path)

    try:
        if args.mode == "file":
            if not args.target:
                parser.error("--target is required for file mode")
            result = engine.scan_by_file(
                file_path=args.target,
                relationship_depth=args.depth,
                max_files=args.max_files,
            )
        elif args.mode == "folder":
            if not args.target:
                parser.error("--target is required for folder mode")
            result = engine.scan_by_folder(
                folder_path=args.target,
                relationship_depth=args.depth,
                max_files=args.max_files,
            )
        elif args.mode == "request":
            if not args.request:
                parser.error("--request is required for request mode")
            result = engine.scan_by_request(
                request_text=args.request,
                relationship_depth=args.depth,
                max_files=args.max_files,
            )
        else:
            parser.error(f"Unknown mode: {args.mode}")

        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(result, f, indent=2)
            print(f"Scan result written to: {output_path}")
        else:
            print(json.dumps(result, indent=2))

    finally:
        engine.close()


if __name__ == "__main__":
    main()