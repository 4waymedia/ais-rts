# ****************************************************************************************
# File: derived_relationship_generator.py
# Location: src/graph/
# Description: Generates graph-neutral derived relationships from extracted facts and
#              semantic labels. Phase 11 of the V1 build plan.
#
# Outputs:
#   data/derived/resolved_dependencies.json  — Resolved internal import links (DEPENDS_ON)
#   data/derived/impact_relationships.json   — LIKELY_IMPACTS from shared entities/configs
#   data/derived/scope_candidates.json       — Intermediate ranking layer for scope queries
#
# Relationship Types Generated:
#   DEPENDS_ON     — File A imports file B (resolved internal imports)
#   LIKELY_IMPACTS — File A likely impacts file B (shared data/config/entrypoint)
#   CALLS          — Symbol calls another symbol (from imports + data entity usage)
#
# Canonical Contract: docs/04_canonical_json_contracts.md §22
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import argparse
import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple


class DerivedRelationshipGenerator:
    """
    Generates derived graph-neutral relationships from extracted canonical data.
    """

    # Canonical file paths
    EXTRACTED_DIR = "extracted"
    SEMANTIC_DIR = "semantic"
    DERIVED_DIR = "derived"

    # Relationship type constants
    REL_DEPENDS_ON = "DEPENDS_ON"
    REL_LIKELY_IMPACTS = "LIKELY_IMPACTS"
    REL_CALLS = "CALLS"
    REL_ENTRYPOINT_TO = "ENTRYPOINT_TO"

    def __init__(self, data_root: str):
        """
        Initialize with path to the data directory.
        """
        self.data_root = Path(data_root)
        self.extracted_dir = self.data_root / self.EXTRACTED_DIR
        self.semantic_dir = self.data_root / self.SEMANTIC_DIR
        self.derived_dir = self.data_root / self.DERIVED_DIR

        # Ensure output directory exists
        self.derived_dir.mkdir(parents=True, exist_ok=True)

        # Data stores
        self.project_manifest: Dict[str, Any] = {}
        self.files: List[Dict[str, Any]] = []
        self.folders: List[Dict[str, Any]] = []
        self.symbols: List[Dict[str, Any]] = []
        self.imports: List[Dict[str, Any]] = []
        self.config_keys: List[Dict[str, Any]] = []
        self.config_usages: List[Dict[str, Any]] = []
        self.data_entities: List[Dict[str, Any]] = []
        self.data_entity_usages: List[Dict[str, Any]] = []
        self.endpoints: List[Dict[str, Any]] = []
        self.endpoint_bindings: List[Dict[str, Any]] = []
        self.external_dependencies: List[Dict[str, Any]] = []
        self.dependency_usages: List[Dict[str, Any]] = []
        self.file_semantics: List[Dict[str, Any]] = []
        self.symbol_semantics: List[Dict[str, Any]] = []
        self.features: List[Dict[str, Any]] = []
        self.responsibilities: List[Dict[str, Any]] = []

        # Lookup indexes
        self.file_by_path: Dict[str, Dict[str, Any]] = {}
        self.file_by_id: Dict[str, Dict[str, Any]] = {}
        self.folder_by_id: Dict[str, Dict[str, Any]] = {}
        self.symbol_by_id: Dict[str, Dict[str, Any]] = {}
        self.symbol_by_qualified_name: Dict[str, Dict[str, Any]] = {}
        self.config_key_by_id: Dict[str, Dict[str, Any]] = {}
        self.data_entity_by_id: Dict[str, Dict[str, Any]] = {}
        self.endpoint_by_id: Dict[str, Dict[str, Any]] = {}
        self.feature_by_id: Dict[str, Dict[str, Any]] = {}
        self.responsibility_by_id: Dict[str, Dict[str, Any]] = {}

        # ID sets for cross-reference
        self.file_ids: Set[str] = set()
        self.symbol_ids: Set[str] = set()
        self.config_key_ids: Set[str] = set()
        self.data_entity_ids: Set[str] = set()
        self.endpoint_ids: Set[str] = set()
        self.feature_ids: Set[str] = set()

        # Project ID
        self.project_id: str = ""

    # -------------------------------------------------------------------------
    # Data Loading
    # -------------------------------------------------------------------------

    def _load_json(self, directory: Path, filename: str) -> List[Dict[str, Any]]:
        """Load a JSON file from the given directory."""
        filepath = directory / filename
        if not filepath.exists():
            print(f"  [WARN] File not found: {filepath}")
            return []
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return [data]
            return data

    def _load_single_json(self, directory: Path, filename: str) -> Dict[str, Any]:
        """Load a JSON file expected to be a single object (dict)."""
        filepath = directory / filename
        if not filepath.exists():
            print(f"  [WARN] File not found: {filepath}")
            return {}
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, list) and len(data) > 0:
                return data[0]
            return data if isinstance(data, dict) else {}

    def load_all_data(self) -> None:
        """Load all canonical JSON data files."""
        print("Loading extracted data...")
        self.project_manifest = self._load_single_json(
            self.extracted_dir, "project_manifest.json"
        )
        self.project_id = self.project_manifest.get("project_id", "proj_unknown")

        self.files = self._load_json(self.extracted_dir, "files.json")
        self.folders = self._load_json(self.extracted_dir, "folders.json")
        self.symbols = self._load_json(self.extracted_dir, "symbols.json")
        self.imports = self._load_json(self.extracted_dir, "imports.json")
        self.config_keys = self._load_json(self.extracted_dir, "config_keys.json")
        self.config_usages = self._load_json(self.extracted_dir, "config_usages.json")
        self.data_entities = self._load_json(self.extracted_dir, "data_entities.json")
        self.data_entity_usages = self._load_json(
            self.extracted_dir, "data_entity_usages.json"
        )
        self.endpoints = self._load_json(self.extracted_dir, "endpoints.json")
        self.endpoint_bindings = self._load_json(
            self.extracted_dir, "endpoint_bindings.json"
        )
        self.external_dependencies = self._load_json(
            self.extracted_dir, "external_dependencies.json"
        )
        self.dependency_usages = self._load_json(
            self.extracted_dir, "dependency_usages.json"
        )

        print("Loading semantic data...")
        self.file_semantics = self._load_json(self.semantic_dir, "file_semantics.json")
        self.symbol_semantics = self._load_json(
            self.semantic_dir, "symbol_semantics.json"
        )
        self.features = self._load_json(self.semantic_dir, "features.json")
        self.responsibilities = self._load_json(
            self.semantic_dir, "responsibilities.json"
        )

        self._build_indexes()

    def _build_indexes(self) -> None:
        """Build lookup indexes for efficient cross-referencing."""
        # Normalize paths for lookup: use / separators, lowercase
        def norm_path(p: str) -> str:
            return p.replace("\\", "/").lower()

        for f in self.files:
            file_id = f.get("file_id", "")
            self.file_by_id[file_id] = f
            self.file_ids.add(file_id)
            path = f.get("path", "")
            self.file_by_path[norm_path(path)] = f

        for s in self.symbols:
            sid = s.get("symbol_id", "")
            self.symbol_by_id[sid] = s
            self.symbol_ids.add(sid)
            qn = s.get("qualified_name", "")
            self.symbol_by_qualified_name[qn] = s

        for c in self.config_keys:
            if isinstance(c, str):
                # config_keys.json stores plain strings (the key name itself)
                cid = c
                self.config_key_by_id[cid] = cid
            else:
                cid = c.get("config_key_id", "")
                self.config_key_by_id[cid] = c
            self.config_key_ids.add(cid)

        for de in self.data_entities:
            deid = de.get("data_entity_id", "")
            self.data_entity_by_id[deid] = de
            self.data_entity_ids.add(deid)

        for ep in self.endpoints:
            epid = ep.get("endpoint_id", "")
            self.endpoint_by_id[epid] = ep
            self.endpoint_ids.add(epid)

        for feat in self.features:
            fid = feat.get("feature_id", "")
            self.feature_by_id[fid] = feat
            self.feature_ids.add(fid)

        for resp in self.responsibilities:
            rid = resp.get("responsibility_id", "")
            self.responsibility_by_id[rid] = resp

        for folder in self.folders:
            fid = folder.get("folder_id", "")
            self.folder_by_id[fid] = folder

    # -------------------------------------------------------------------------
    # ID Generation
    # -------------------------------------------------------------------------

    def _generate_relationship_id(self, rel_type: str, source_id: str, target_id: str) -> str:
        """Generate a deterministic relationship ID."""
        raw = f"{rel_type}|{source_id}|{target_id}"
        h = hashlib.sha256(raw.encode()).hexdigest()[:16]
        return f"rel_{h}"

    def _generate_scope_candidate_id(self, request_id: str, candidate_id: str) -> str:
        """Generate a deterministic scope candidate ID."""
        raw = f"{request_id}|{candidate_id}"
        h = hashlib.sha256(raw.encode()).hexdigest()[:12]
        return f"sc_{h}"

    # -------------------------------------------------------------------------
    # Relationship Generation — Resolved Dependencies (DEPENDS_ON)
    # -------------------------------------------------------------------------

    def _try_resolve_import_to_file(self, module: str) -> Optional[str]:
        """
        Try to resolve an import module path to a known file ID.
        Attempts various path normalizations.
        """
        # Normalize module path: dots to slashes
        path_candidates = []
        base = module.replace(".", "/")

        # Try direct match
        path_candidates.append(f"{base}.py")
        path_candidates.append(f"{base}/__init__.py")

        # Try src/ prefix
        path_candidates.append(f"src/{base}.py")
        path_candidates.append(f"src/{base}/__init__.py")

        # Try one level of parent
        parts = base.split("/")
        if len(parts) > 1:
            parent = "/".join(parts[:-1])
            child = parts[-1]
            path_candidates.append(f"{parent}/{child}.py")
            path_candidates.append(f"src/{parent}/{child}.py")

        # Check each candidate
        for candidate in path_candidates:
            normalized = candidate.replace("\\", "/").lower()
            if normalized in self.file_by_path:
                return self.file_by_path[normalized].get("file_id", "")
            # Also try without lowercasing
            for path, file_obj in self.file_by_path.items():
                if path.endswith(normalized) or path == normalized:
                    return file_obj.get("file_id", "")

        return None

    def generate_resolved_dependencies(self) -> List[Dict[str, Any]]:
        """
        Generate DEPENDS_ON relationships by resolving internal imports.
        Creates file-to-file dependency links where one file imports another.
        """
        print("  Resolving internal import dependencies...")
        relationships: List[Dict[str, Any]] = []
        seen_pairs: Set[Tuple[str, str]] = set()

        for imp in self.imports:
            source_file_id = imp.get("source_file_id") or imp.get("file_id", "")
            if not source_file_id:
                continue

            # Skip stdlib imports — they're external
            classification = imp.get("classification", "")
            if classification in ("stdlib", "external"):
                continue

            module = imp.get("module", "")
            if not module:
                continue

            # Try to resolve the module to an internal file
            target_file_id = self._try_resolve_import_to_file(module)

            # Also check target_file_id if the extractor already resolved it
            if not target_file_id:
                target_file_id = imp.get("target_file_id")

            if target_file_id and target_file_id in self.file_by_id:
                pair = (source_file_id, target_file_id)
                if pair not in seen_pairs:
                    seen_pairs.add(pair)

                    rel_id = self._generate_relationship_id(
                        self.REL_DEPENDS_ON, source_file_id, target_file_id
                    )

                    # Calculate a simple strength based on import type
                    imp_type = imp.get("import_type", "module")
                    strength = 0.7 if imp_type == "from_import" else 0.6

                    relationships.append({
                        "relationship_id": rel_id,
                        "project_id": self.project_id,
                        "relationship_type": self.REL_DEPENDS_ON,
                        "source_kind": "file",
                        "source_id": source_file_id,
                        "target_kind": "file",
                        "target_id": target_file_id,
                        "strength": round(strength, 2),
                        "origin": "derived",
                        "reason": (
                            f"Resolved internal import: {imp.get('import_text', module)}"
                        ),
                    })

        print(f"  Generated {len(relationships)} DEPENDS_ON relationships")
        return relationships

    # -------------------------------------------------------------------------
    # Relationship Generation — Impact Relationships (LIKELY_IMPACTS)
    # -------------------------------------------------------------------------

    def _get_file_entity_ids(self, file_id: str) -> Set[str]:
        """Get all data entity IDs used by a file."""
        entity_ids: Set[str] = set()
        for usage in self.data_entity_usages:
            sid = usage.get("source_id", "")
            if sid == file_id:
                deid = usage.get("data_entity_id", "")
                if deid:
                    entity_ids.add(deid)
        return entity_ids

    def _get_file_config_key_ids(self, file_id: str) -> Set[str]:
        """Get all config key IDs used by a file."""
        config_ids: Set[str] = set()
        for usage in self.config_usages:
            sid = usage.get("source_id", "")
            if sid == file_id:
                ckid = usage.get("config_key_id", "")
                if ckid:
                    config_ids.add(ckid)
        return config_ids

    def _get_file_endpoint_ids(self, file_id: str) -> Set[str]:
        """Get all endpoint IDs bound to a file."""
        endpoint_ids: Set[str] = set()
        for binding in self.endpoint_bindings:
            target_id = binding.get("target_id", "")
            if target_id == file_id:
                epid = binding.get("endpoint_id", "")
                if epid:
                    endpoint_ids.add(epid)
        return endpoint_ids

    def _get_file_imported_file_ids(self, file_id: str) -> Set[str]:
        """Get all file IDs that this file imports (from resolved dependencies)."""
        imported: Set[str] = set()
        for imp in self.imports:
            source_id = imp.get("source_file_id") or imp.get("file_id", "")
            if source_id != file_id:
                continue

            classification = imp.get("classification", "")
            if classification in ("stdlib", "external"):
                continue

            module = imp.get("module", "")
            target = self._try_resolve_import_to_file(module)
            if not target:
                target = imp.get("target_file_id")

            if target and target in self.file_by_id:
                imported.add(target)

        return imported

    def generate_impact_relationships(self) -> List[Dict[str, Any]]:
        """
        Generate LIKELY_IMPACTS relationships based on:
        1. Direct imports (file A imports file B → A impacts B)
        2. Shared data entities (files using same entity → mutual impact)
        3. Shared config keys (files using same config → mutual impact)
        4. Entrypoint adjacency (files bound to same endpoint → mutual impact)
        """
        print("  Generating impact relationships...")
        relationships: List[Dict[str, Any]] = []
        seen_pairs: Set[Tuple[str, str, str]] = set()

        # 1. Direct import impacts
        print("    [1/4] Direct import impacts...")
        for imp in self.imports:
            source_id = imp.get("source_file_id") or imp.get("file_id", "")
            if not source_id or source_id not in self.file_by_id:
                continue

            classification = imp.get("classification", "")
            if classification in ("stdlib", "external"):
                continue

            module = imp.get("module", "")
            target = self._try_resolve_import_to_file(module)
            if not target:
                target = imp.get("target_file_id")

            if target and target in self.file_by_id and source_id != target:
                pair = (source_id, target, "import")
                if pair not in seen_pairs:
                    seen_pairs.add(pair)
                    rel_id = self._generate_relationship_id(
                        self.REL_LIKELY_IMPACTS, source_id, target
                    )
                    relationships.append({
                        "relationship_id": rel_id,
                        "project_id": self.project_id,
                        "relationship_type": self.REL_LIKELY_IMPACTS,
                        "source_kind": "file",
                        "source_id": source_id,
                        "target_kind": "file",
                        "target_id": target,
                        "strength": 0.75,
                        "origin": "derived",
                        "reason": (
                            f"File imports {self.file_by_id.get(target, {}).get('path', target)}"
                        ),
                    })

        # 2. Shared data entity impacts
        print("    [2/4] Shared data entity impacts...")
        file_entity_map: Dict[str, Set[str]] = {}
        for usage in self.data_entity_usages:
            sid = usage.get("source_id", "")
            deid = usage.get("data_entity_id", "")
            if sid and deid and sid in self.file_by_id:
                if sid not in file_entity_map:
                    file_entity_map[sid] = set()
                file_entity_map[sid].add(deid)

        for file_a, entities_a in file_entity_map.items():
            for file_b, entities_b in file_entity_map.items():
                if file_a >= file_b:
                    continue
                shared = entities_a & entities_b
                if shared:
                    # Weight by number of shared entities
                    strength = min(0.5 + (len(shared) * 0.08), 0.9)
                    entity_names = []
                    for eid in shared:
                        entity = self.data_entity_by_id.get(eid, {})
                        entity_names.append(entity.get("name", eid))
                    entity_str = ", ".join(sorted(entity_names)[:3])

                    pair = (file_a, file_b, "entity")
                    if pair not in seen_pairs:
                        seen_pairs.add(pair)
                        rel_id = self._generate_relationship_id(
                            self.REL_LIKELY_IMPACTS, file_a, file_b
                        )
                        relationships.append({
                            "relationship_id": rel_id,
                            "project_id": self.project_id,
                            "relationship_type": self.REL_LIKELY_IMPACTS,
                            "source_kind": "file",
                            "source_id": file_a,
                            "target_kind": "file",
                            "target_id": file_b,
                            "strength": round(strength, 2),
                            "origin": "derived",
                            "reason": (
                                f"Shared data entities: {entity_str}"
                            ),
                        })

        # 3. Shared config key impacts
        print("    [3/4] Shared config key impacts...")
        file_config_map: Dict[str, Set[str]] = {}
        for usage in self.config_usages:
            sid = usage.get("source_id", "")
            ckid = usage.get("config_key_id", "")
            if sid and ckid and sid in self.file_by_id:
                if sid not in file_config_map:
                    file_config_map[sid] = set()
                file_config_map[sid].add(ckid)

        for file_a, configs_a in file_config_map.items():
            for file_b, configs_b in file_config_map.items():
                if file_a >= file_b:
                    continue
                shared = configs_a & configs_b
                if shared:
                    strength = min(0.4 + (len(shared) * 0.05), 0.7)
                    config_names = []
                    for cid in shared:
                        cfg = self.config_key_by_id.get(cid, {})
                        config_names.append(cfg if isinstance(cfg, str) else cfg.get("name", cid))
                    config_str = ", ".join(sorted(config_names)[:3])

                    pair = (file_a, file_b, "config")
                    if pair not in seen_pairs:
                        seen_pairs.add(pair)
                        rel_id = self._generate_relationship_id(
                            self.REL_LIKELY_IMPACTS, file_a, file_b
                        )
                        relationships.append({
                            "relationship_id": rel_id,
                            "project_id": self.project_id,
                            "relationship_type": self.REL_LIKELY_IMPACTS,
                            "source_kind": "file",
                            "source_id": file_a,
                            "target_kind": "file",
                            "target_id": file_b,
                            "strength": round(strength, 2),
                            "origin": "derived",
                            "reason": (
                                f"Shared config keys: {config_str}"
                            ),
                        })

        # 4. Entrypoint adjacency impacts
        print("    [4/4] Entrypoint adjacency impacts...")
        endpoint_file_map: Dict[str, Set[str]] = {}
        for binding in self.endpoint_bindings:
            epid = binding.get("endpoint_id", "")
            target_id = binding.get("target_id", "")
            if epid and target_id and target_id in self.file_by_id:
                if epid not in endpoint_file_map:
                    endpoint_file_map[epid] = set()
                endpoint_file_map[epid].add(target_id)

        for epid, file_set in endpoint_file_map.items():
            file_list = list(file_set)
            for i in range(len(file_list)):
                for j in range(i + 1, len(file_list)):
                    file_a = file_list[i]
                    file_b = file_list[j]
                    pair = (file_a, file_b, "endpoint")
                    if pair not in seen_pairs:
                        seen_pairs.add(pair)
                        ep_name = self.endpoint_by_id.get(epid, {}).get(
                            "name", epid
                        )
                        rel_id = self._generate_relationship_id(
                            self.REL_LIKELY_IMPACTS, file_a, file_b
                        )
                        relationships.append({
                            "relationship_id": rel_id,
                            "project_id": self.project_id,
                            "relationship_type": self.REL_LIKELY_IMPACTS,
                            "source_kind": "file",
                            "source_id": file_a,
                            "target_kind": "file",
                            "target_id": file_b,
                            "strength": 0.6,
                            "origin": "derived",
                            "reason": (
                                f"Bound to same endpoint: {ep_name}"
                            ),
                        })

        print(f"  Generated {len(relationships)} LIKELY_IMPACTS relationships")
        return relationships

    # -------------------------------------------------------------------------
    # Scope Candidates Generation
    # -------------------------------------------------------------------------

    def generate_scope_candidates(self) -> List[Dict[str, Any]]:
        """
        Generate scope candidate records for each file with relevance scoring.
        Uses feature alignment, responsibility alignment, and import centrality.
        """
        print("  Generating scope candidates...")
        candidates: List[Dict[str, Any]] = []
        DEFAULT_REQUEST_ID = "req_initial_scan"

        # Compute import centrality — files that are imported by many others
        import_target_count: Dict[str, int] = {}
        for imp in self.imports:
            source_id = imp.get("source_file_id") or imp.get("file_id", "")
            classification = imp.get("classification", "")
            if classification in ("stdlib", "external"):
                continue
            module = imp.get("module", "")
            target = self._try_resolve_import_to_file(module)
            if not target:
                target = imp.get("target_file_id")
            if target and target in self.file_by_id and source_id != target:
                import_target_count[target] = import_target_count.get(target, 0) + 1

        # Compute data entity centrality
        entity_usage_count: Dict[str, int] = {}
        for usage in self.data_entity_usages:
            sid = usage.get("source_id", "")
            if sid in self.file_by_id:
                entity_usage_count[sid] = entity_usage_count.get(sid, 0) + 1

        # Compute config usage centrality
        config_usage_count: Dict[str, int] = {}
        for usage in self.config_usages:
            sid = usage.get("source_id", "")
            if sid in self.file_by_id:
                config_usage_count[sid] = config_usage_count.get(sid, 0) + 1

        # Compute feature and responsibility alignment
        file_feature_map: Dict[str, List[str]] = {}
        file_responsibility_map: Dict[str, List[str]] = {}
        for fs in self.file_semantics:
            fid = fs.get("file_id", "")
            file_feature_map[fid] = fs.get("feature_ids", [])
            file_responsibility_map[fid] = fs.get("responsibility_ids", [])

        # Build candidate for each file
        for file_obj in self.files:
            file_id = file_obj.get("file_id", "")
            file_path = file_obj.get("path", "")
            file_type = file_obj.get("file_type", "unknown")

            # Compute relevance score components
            import_score = min(import_target_count.get(file_id, 0) * 0.15, 0.5)
            entity_score = min(entity_usage_count.get(file_id, 0) * 0.05, 0.3)
            config_score = min(config_usage_count.get(file_id, 0) * 0.03, 0.15)

            # Feature alignment bonus
            feature_ids = file_feature_map.get(file_id, [])
            feature_bonus = min(len(feature_ids) * 0.1, 0.3)

            # File type base score
            type_base = {
                "service": 0.3,
                "model": 0.3,
                "route": 0.25,
                "worker": 0.25,
                "cli": 0.2,
                "config": 0.2,
                "schema": 0.2,
                "helper": 0.15,
                "test": 0.05,
                "component": 0.15,
                "prompt": 0.1,
                "sql": 0.1,
                "documentation": 0.05,
            }.get(file_type, 0.1)

            relevance_score = round(
                min(import_score + entity_score + config_score + feature_bonus + type_base, 1.0),
                2,
            )

            # Build match reasons
            match_reasons: List[str] = []
            if import_target_count.get(file_id, 0) > 0:
                match_reasons.append(f"imported_by:{import_target_count[file_id]}_files")
            if entity_usage_count.get(file_id, 0) > 0:
                match_reasons.append(f"data_entity_usage:{entity_usage_count[file_id]}")
            if feature_ids:
                for fid in feature_ids[:2]:
                    feat = self.feature_by_id.get(fid, {})
                    match_reasons.append(f"feature_match:{feat.get('slug', fid)}")
            if file_type in ("service", "model", "route"):
                match_reasons.append(f"role:{file_type}")

            candidate_id = self._generate_scope_candidate_id(
                DEFAULT_REQUEST_ID, file_id
            )

            candidates.append({
                "scope_candidate_id": candidate_id,
                "project_id": self.project_id,
                "request_id": DEFAULT_REQUEST_ID,
                "candidate_kind": "file",
                "candidate_id": file_id,
                "candidate_path": file_path,
                "relevance_score": relevance_score,
                "match_reasons": match_reasons,
            })

        # Sort by relevance (descending)
        candidates.sort(key=lambda c: c["relevance_score"], reverse=True)

        print(f"  Generated {len(candidates)} scope candidates")
        return candidates

    # -------------------------------------------------------------------------
    # Data Export
    # -------------------------------------------------------------------------

    def _save_json(
        self, data: Any, directory: Path, filename: str
    ) -> None:
        """Save data to a JSON file."""
        filepath = directory / filename
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        file_count = len(data) if isinstance(data, list) else 1
        print(f"  Saved {file_count} records to {filepath}")

    def run(self) -> None:
        """Execute the full derived relationship generation pipeline."""
        print("=" * 60)
        print("Phase 11 — Derived Relationship Generator")
        print("=" * 60)
        print()

        self.load_all_data()
        print()

        stage_start = datetime.now()

        # 1. Generate resolved dependencies (DEPENDS_ON)
        print("[1/3] Generating resolved dependencies...")
        resolved_deps = self.generate_resolved_dependencies()
        self._save_json(resolved_deps, self.derived_dir, "resolved_dependencies.json")
        print()

        # 2. Generate impact relationships (LIKELY_IMPACTS)
        print("[2/3] Generating impact relationships...")
        impact_rels = self.generate_impact_relationships()
        self._save_json(impact_rels, self.derived_dir, "impact_relationships.json")
        print()

        # 3. Generate scope candidates
        print("[3/3] Generating scope candidates...")
        scope_candidates = self.generate_scope_candidates()
        self._save_json(scope_candidates, self.derived_dir, "scope_candidates.json")
        print()

        elapsed = (datetime.now() - stage_start).total_seconds()
        print(f"Phase 11 complete in {elapsed:.2f}s")
        print(f"  DEPENDS_ON relationships:     {len(resolved_deps)}")
        print(f"  LIKELY_IMPACTS relationships:  {len(impact_rels)}")
        print(f"  Scope candidates:             {len(scope_candidates)}")


def main():
    parser = argparse.ArgumentParser(
        description="Generate derived graph-neutral relationships (Phase 11)"
    )
    parser.add_argument(
        "--data-root",
        type=str,
        default="data",
        help="Path to the data directory (default: data)",
    )
    args = parser.parse_args()

    generator = DerivedRelationshipGenerator(args.data_root)
    generator.run()


if __name__ == "__main__":
    main()