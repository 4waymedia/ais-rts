# ****************************************************************************************
# File: scope_engine.py
# Location: src/scope/
# Description: Scope Query Engine — converts natural language intent into verified,
#              dependency-aware code scope packets. Queries the Kùzu graph projection
#              to resolve files, symbols, endpoints, configs, entities, and impacts.
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import kuzu

sys.path.insert(0, str(Path(__file__).parent))  # for traversal.py
sys.path.insert(0, str(Path(__file__).parent.parent / "graph"))

from graph_registry import DEFAULT_DB_PATH
from graph_schema import NODE_SCHEMAS
from traversal import BoundedGraphTraversal


# ── Intent Classification ──────────────────────────────────────────────────

INTENT_PATTERNS = {
    "modify_existing_feature": [
        r"chang(e|ing)\b", r"modif(y|ying)\b", r"updat(e|ing)\b", r"fix\b",
        r"adjust\b", r"refactor\b", r"improv(e|ing)\b", r"enhanc(e|ing)\b",
    ],
    "add_feature": [
        r"add\b", r"creat(e|ing)\b", r"implement\b", r"build\b", r"new\b",
        r"introduc(e|ing)\b",
    ],
    "fix_bug": [
        r"bug\b", r"error\b", r"crash\b", r"broken\b", r"fail(s|ing|ed)\b",
        r"wrong\b", r"incorrect\b", r"issu(e|ing)\b",
    ],
    "trace_behavior": [
        r"how (does|is|are)\b", r"trace\b", r"explain\b", r"understand\b",
        r"where\b", r"what\b",
    ],
}

FEATURE_KEYWORDS = {
    "authentication": ["auth", "login", "logout", "token", "session", "password", "jwt", "oauth"],
    "users": ["user", "profile", "account", "registration", "signup"],
    "configuration": ["config", "env", "setting", "environment", "variable"],
    "data_modeling": ["model", "entity", "schema", "database", "table", "column"],
    "api_routes": ["route", "endpoint", "api", "request", "response", "handler"],
    "testing": ["test", "pytest", "unittest", "mock", "fixture", "assert"],
    "cli": ["cli", "command", "argparse", "click", "typer"],
    "worker": ["worker", "queue", "task", "job", "celery", "background"],
}

# ── Entity Extraction ──────────────────────────────────────────────────────

_FILE_PATH_RE = re.compile(r'(?:src|tests|app|scripts|hooks|docs)/[\w/]+\.\w+')
_CLASS_NAME_RE = re.compile(r'\b([A-Z][a-zA-Z0-9_]+)\b')
_CONFIG_KEY_RE = re.compile(r'[A-Z_]{3,}')


def extract_entities(text: str) -> Dict[str, List[str]]:
    """Extract named entities from request text for targeted graph search."""
    return {
        "file_paths": _FILE_PATH_RE.findall(text)[:5],
        "class_names": _CLASS_NAME_RE.findall(text)[:5],
        "config_keys": _CONFIG_KEY_RE.findall(text)[:5],
    }


def _determine_strategy(intent_type: str, entities: Dict[str, List[str]]) -> str:
    """Determine the best query strategy based on intent and available entities."""
    if entities["file_paths"]:
        return "file_lookup"
    if entities["class_names"] or entities["config_keys"]:
        return "symbol_search"
    if intent_type == "modify_existing_feature":
        return "feature_match"
    if intent_type == "trace_behavior":
        return "broad_search"
    return "keyword_fallback"


def classify_intent(request_text: str) -> Dict[str, Any]:
    """Classify a natural language request into intent type and features.

    Returns:
        dict with keys: type, confidence, matched_features, keywords
    """
    text_lower = request_text.lower()

    # Score intent types
    scores = {}
    for intent_type, patterns in INTENT_PATTERNS.items():
        score = 0
        for pattern in patterns:
            if re.search(pattern, text_lower):
                score += 1
        scores[intent_type] = score / len(patterns) if patterns else 0

    best_type = max(scores, key=scores.get)
    confidence = min(scores[best_type] * 2.0, 1.0)  # Scale confidence

    # Match feature keywords
    matched_features = []
    for feature, keywords in FEATURE_KEYWORDS.items():
        for kw in keywords:
            if kw in text_lower:
                matched_features.append(feature)
                break

    # Extract potential keywords from the text itself
    words = re.findall(r'\b[a-z_]{3,}\b', text_lower)
    stopwords = {"the", "and", "for", "that", "this", "with", "from", "need", "when", "what", "how", "does", "are", "have", "has", "been", "would", "could", "should", "will", "can", "may", "might"}
    keywords = [w for w in words if w not in stopwords and w not in str(INTENT_PATTERNS)]

    # Extract named entities and determine query strategy
    entities = extract_entities(text_lower)
    strategy = _determine_strategy(best_type, entities)

    return {
        "type": best_type,
        "confidence": round(confidence, 2),
        "matched_features": matched_features,
        "keywords": keywords[:10],
        "entities": entities,
        "suggested_query_strategy": strategy,
    }


# ── Scope Resolver ─────────────────────────────────────────────────────────

class ScopeResolver:
    """Resolves intent scope by querying the Kùzu graph database."""

    def __init__(self, db_path: str):
        """Initialize the scope resolver with a Kùzu database path."""
        self.db_path = Path(db_path)
        self.db = kuzu.Database(str(self.db_path))
        self.conn = kuzu.Connection(self.db)

    def close(self):
        """Close the database connection."""
        self.conn = None
        self.db = None

    def _execute(self, query: str) -> List[List[Any]]:
        """Execute a Cypher query and return results as list of rows."""
        result = self.conn.execute(query)
        rows = []
        while result.has_next():
            rows.append(result.get_next())
        return rows

    def find_by_feature(self, feature_name: str) -> List[str]:
        """Find file IDs associated with a given feature."""
        rows = self._execute(
            f"MATCH (f:File)-[:BELONGS_TO_FEATURE]->(feat:Feature) "
            f"WHERE feat.id = '{feature_name}' "
            f"RETURN f.id"
        )
        return [row[0] for row in rows if row]

    def find_by_responsibility(self, responsibility_name: str) -> List[str]:
        """Find file IDs associated with a given responsibility."""
        rows = self._execute(
            f"MATCH (f:File)-[:HAS_RESPONSIBILITY]->(resp:Responsibility) "
            f"WHERE resp.id = '{responsibility_name}' "
            f"RETURN f.id"
        )
        return [row[0] for row in rows if row]

    def find_by_keyword(self, keyword: str) -> List[str]:
        """Fuzzy find files by keyword across features, responsibilities, symbol names."""
        file_ids: Set[str] = set()

        # Search feature names
        rows = self._execute(
            f"MATCH (f:File)-[:BELONGS_TO_FEATURE]->(feat:Feature) "
            f"WHERE feat.id CONTAINS '{keyword}' "
            f"RETURN f.id"
        )
        file_ids.update(row[0] for row in rows if row)

        # Search responsibility names
        rows = self._execute(
            f"MATCH (f:File)-[:HAS_RESPONSIBILITY]->(resp:Responsibility) "
            f"WHERE resp.id CONTAINS '{keyword}' "
            f"RETURN f.id"
        )
        file_ids.update(row[0] for row in rows if row)

        # Search symbol names
        rows = self._execute(
            f"MATCH (f:File)-[:DEFINES]->(sym:Symbol), "
            f"(sym)-[:SYMBOL_HAS_SEMANTICS]->(sem:SymbolSemantics) "
            f"WHERE sym.id CONTAINS '{keyword}' "
            f"RETURN f.id"
        )
        file_ids.update(row[0] for row in rows if row)

        return list(file_ids)

    def get_file_details(self, file_id: str) -> Dict[str, Any]:
        """Get detailed information about a specific file."""
        result: Dict[str, Any] = {"file_id": file_id}

        # Get symbols
        symbols = self._execute(
            f"MATCH (f:File)-[:DEFINES]->(sym:Symbol) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN sym.id"
        )
        result["symbol_ids"] = [row[0] for row in symbols if row]

        # Get imports
        imports = self._execute(
            f"MATCH (f:File)-[:IMPORTS]->(imp:Import) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN imp.id"
        )
        result["import_ids"] = [row[0] for row in imports if row]

        # Get endpoints
        endpoints = self._execute(
            f"MATCH (f:File)-[:BINDS_TO]->(ep:Endpoint) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN ep.id"
        )
        result["endpoint_ids"] = [row[0] for row in endpoints if row]

        # Get config keys used
        configs = self._execute(
            f"MATCH (f:File)-[r:USES_CONFIG]->(ck:ConfigKey) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN ck.id"
        )
        result["config_keys"] = [row[0] for row in configs if row]

        # Get data entities used
        entities = self._execute(
            f"MATCH (f:File)-[r:USES_ENTITY]->(de:DataEntity) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN de.id"
        )
        result["data_entities"] = [row[0] for row in entities if row]

        # Get features
        features = self._execute(
            f"MATCH (f:File)-[:BELONGS_TO_FEATURE]->(feat:Feature) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN feat.id"
        )
        result["feature_ids"] = [row[0] for row in features if row]

        # Get responsibilities
        responsibilities = self._execute(
            f"MATCH (f:File)-[:HAS_RESPONSIBILITY]->(resp:Responsibility) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN resp.id"
        )
        result["responsibility_ids"] = [row[0] for row in responsibilities if row]

        # Get parent folder
        folders = self._execute(
            f"MATCH (f:File)-[:BELONGS_TO]->(d:Folder) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN d.id"
        )
        result["folder_id"] = rows[0][0] if (rows := folders) and rows else None

        # Get likely impacts via bounded traversal (replaces old LIKELY_IMPACTS table)
        try:
            traversal = BoundedGraphTraversal(str(self.db_path))
            traversal.open()
            try:
                impact_result = traversal.traversal_to_impact_candidates(
                    seed_id=file_id,
                    max_depth=3,
                    max_nodes=100,
                )
                result["likely_impacts"] = [
                    c["file_id"] for c in impact_result.get("impact_candidates", [])
                ]
            finally:
                traversal.close()
        except Exception:
            result["likely_impacts"] = []

        return result

    def get_symbol_details(self, symbol_id: str) -> Dict[str, Any]:
        """Get detailed information about a symbol."""
        result: Dict[str, Any] = {"symbol_id": symbol_id}

        # Get symbol semantics
        semantics = self._execute(
            f"MATCH (sym:Symbol)-[:SYMBOL_HAS_SEMANTICS]->(sem:SymbolSemantics) "
            f"WHERE sym.id = '{symbol_id}' "
            f"RETURN sem.id"
        )
        result["semantic_id"] = rows[0][0] if (rows := semantics) and rows else None

        # Get parent file
        files = self._execute(
            f"MATCH (f:File)-[:DEFINES]->(sym:Symbol) "
            f"WHERE sym.id = '{symbol_id}' "
            f"RETURN f.id"
        )
        result["file_id"] = rows[0][0] if (rows := files) and rows else None

        return result

    def get_all_features(self) -> List[str]:
        """Get all feature IDs."""
        rows = self._execute("MATCH (f:Feature) RETURN f.id")
        return [row[0] for row in rows]

    def get_all_responsibilities(self) -> List[str]:
        """Get all responsibility IDs."""
        rows = self._execute("MATCH (r:Responsibility) RETURN r.id")
        return [row[0] for row in rows]

    def get_all_files(self) -> List[str]:
        """Get all file IDs."""
        rows = self._execute("MATCH (f:File) RETURN f.id")
        return [row[0] for row in rows]


# ── Scope Packet Builder ────────────────────────────────────────────────────

class ScopePacketBuilder:
    """Builds structured scope packets from resolved graph data."""

    def __init__(self, resolver: ScopeResolver):
        self.resolver = resolver

    def build_scope_packet(
        self,
        request_text: str,
        request_id: str = "req_001",
        project_id: str = "unknown",
    ) -> Dict[str, Any]:
        """Build a complete scope packet from a natural language request.

        Args:
            request_text: The user's natural language request
            request_id: Unique identifier for this request
            project_id: Project identifier

        Returns:
            Complete scope packet as a dictionary
        """
        intent = classify_intent(request_text)
        file_ids: Set[str] = set()
        ranked_files: List[tuple] = []  # (file_id, relevance_score)

        # Route by query strategy
        strategy = intent.get("suggested_query_strategy", "keyword_fallback")
        entities = intent.get("entities", {})

        if strategy == "file_lookup":
            # Direct file path search
            for path in entities.get("file_paths", []):
                norm = path.replace("\\", "/")
                rows = self.resolver._execute(
                    f"MATCH (f:File) WHERE f.path CONTAINS '{norm}' RETURN f.id"
                )
                for row in rows:
                    if row[0]:
                        ranked_files.append((str(row[0]), 0.95))

        if strategy == "symbol_search":
            # Search by class names or config keys
            for name in entities.get("class_names", []):
                for fid in self.resolver.find_by_keyword(name):
                    ranked_files.append((fid, 0.7))
            for key in entities.get("config_keys", []):
                for fid in self.resolver.find_by_keyword(key.lower()):
                    ranked_files.append((fid, 0.6))

        if strategy == "feature_match" or len(ranked_files) == 0:
            # Search by matched features
            for feature in intent["matched_features"]:
                for fid in self.resolver.find_by_feature(feature):
                    ranked_files.append((fid, 0.8))
                for fid in self.resolver.find_by_responsibility(feature):
                    ranked_files.append((fid, 0.7))

        if len(ranked_files) == 0:
            # Fallback: search by keywords
            for keyword in intent["keywords"]:
                for fid in self.resolver.find_by_keyword(keyword):
                    ranked_files.append((fid, 0.5))

        # Deduplicate and take top-ranked
        seen: Set[str] = set()
        for fid, score in sorted(ranked_files, key=lambda x: x[1], reverse=True):
            if fid not in seen:
                seen.add(fid)
                file_ids.add(fid)
            if len(file_ids) >= 25:
                break

        # Build file details
        core_files = []
        for fid in file_ids:
            details = self.resolver.get_file_details(fid)
            core_files.append(details)

        # Collect all referenced entities
        all_symbols = set()
        all_endpoints = set()
        all_configs = set()
        all_entities = set()
        all_features = set()
        all_responsibilities = set()
        all_impacts = set()

        for f in core_files:
            all_symbols.update(f.get("symbol_ids", []))
            all_endpoints.update(f.get("endpoint_ids", []))
            all_configs.update(f.get("config_keys", []))
            all_entities.update(f.get("data_entities", []))
            all_features.update(f.get("feature_ids", []))
            all_responsibilities.update(f.get("responsibility_ids", []))
            all_impacts.update(f.get("likely_impacts", []))

        # Build core symbols
        core_symbols = []
        for sid in list(all_symbols)[:20]:
            details = self.resolver.get_symbol_details(sid)
            core_symbols.append(details)

        # Build impact details
        impact_details = []
        for iid in list(all_impacts)[:20]:
            details = self.resolver.get_file_details(iid)
            impact_details.append(details)

        # Assemble packet
        packet = {
            "request_id": request_id,
            "project_id": project_id,
            "request_text": request_text,
            "resolved_intent": {
                "type": intent["type"],
                "features": intent["matched_features"],
                "confidence": intent["confidence"],
            },
            "matched_features": list(all_features),
            "core_files": core_files,
            "core_symbols": core_symbols,
            "entrypoints": list(all_endpoints),
            "config_keys": list(all_configs),
            "data_entities": list(all_entities),
            "likely_impacts": [f.get("file_id") for f in impact_details if f.get("file_id")],
            "review_order": [f.get("file_id") for f in core_files if f.get("file_id")],
            "unknowns": [],
            "excluded": [],
            "validation_suggestions": [],
            "statistics": {
                "total_files": len(core_files),
                "total_symbols": len(all_symbols),
                "total_endpoints": len(all_endpoints),
                "total_configs": len(all_configs),
                "total_entities": len(all_entities),
                "total_impacts": len(all_impacts),
            },
        }

        return packet


# ── CLI Entrypoint ──────────────────────────────────────────────────────────

def main():
    """CLI for testing the scope engine."""
    import argparse

    parser = argparse.ArgumentParser(description="AIS-RTS Scope Query Engine")
    parser.add_argument("--request", "-r", type=str, help="Natural language request")
    parser.add_argument(
        "--db-path",
        type=str,
        default=".ais-rts/data/graph/graph.kuzudb",
        help="Path to Kùzu database",
    )
    parser.add_argument(
        "--request-id",
        type=str,
        default="req_cli_001",
        help="Request identifier",
    )
    parser.add_argument(
        "--project-id",
        type=str,
        default="ais-rts",
        help="Project identifier",
    )
    parser.add_argument(
        "--output",
        "-o",
        type=str,
        default=None,
        help="Output file path (if not specified, prints to stdout)",
    )

    args = parser.parse_args()

    if not args.request:
        parser.error("--request is required")

    resolver = ScopeResolver(args.db_path)
    builder = ScopePacketBuilder(resolver)

    try:
        packet = builder.build_scope_packet(
            request_text=args.request,
            request_id=args.request_id,
            project_id=args.project_id,
        )

        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(packet, f, indent=2)
            print(f"Scope packet written to: {output_path}")
        else:
            print(json.dumps(packet, indent=2))

    finally:
        resolver.close()


if __name__ == "__main__":
    main()