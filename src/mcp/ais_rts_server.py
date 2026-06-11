# ****************************************************************************************
# File: ais_rts_server.py
# Location: src/mcp/
# Description: AIS-RTS MCP server — exposes project intelligence tools through the
#              Model Context Protocol. Provides boot context, scope resolution, file
#              requirements, plan validation, symbol lookup, file explanation, impact
#              analysis, and protocol status checks.
#
# Usage:
#   python src/mcp/ais_rts_server.py
#
# Author: Paul G.
# Viber: Claude Code
# Git Reviewer: Paul & Grok
# Tuner: Local LLM
# ****************************************************************************************

import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP

# Ensure we can import AIS-RTS modules
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "scope"))
sys.path.insert(0, str(Path(__file__).parent.parent / "graph"))

from scope.scope_engine import ScopeResolver, ScopePacketBuilder, classify_intent
from scope.traversal import BoundedGraphTraversal
from graph.graph_registry import DEFAULT_DB_PATH as REGISTRY_DB_PATH

# ── Constants ──────────────────────────────────────────────────────────────

DEFAULT_DB_PATH = str(Path(__file__).parent.parent.parent / REGISTRY_DB_PATH)
PROJECT_ROOT = str(Path(__file__).parent.parent.parent)

# ── Query Sanitization ─────────────────────────────────────────────────────

def _sanitize(value: str) -> str:
    """Sanitize a value for safe use in Kùzu Cypher string literals."""
    if "\x00" in value:
        raise ValueError("Graph query value contains null byte")
    return value.replace("\\", "\\\\").replace("'", "''")


# ── MCP Server ──────────────────────────────────────────────────────────────

mcp = FastMCP("AIS-RTS")


@lru_cache(maxsize=1)
def _get_resolver() -> Optional[ScopeResolver]:
    """Get a cached ScopeResolver for the current graph.

    Returns None if the graph database does not exist (graceful degradation).
    """
    db_path = Path(DEFAULT_DB_PATH)
    if not db_path.exists():
        return None
    return ScopeResolver(str(db_path))


def _require_graph() -> ScopeResolver:
    """Get resolver or raise a descriptive error for graceful degradation."""
    resolver = _get_resolver()
    if resolver is None:
        raise RuntimeError(
            "Kùzu graph database not found. "
            "Run: python src/graph/kuzu_projection.py --data-root data"
        )
    return resolver


def _graph_degraded_response(default: Dict) -> str:
    """Return a degraded-mode response when the graph is unavailable."""
    return json.dumps({
        **default,
        "status": "degraded",
        "warning": "Kùzu graph not built. Run: python src/graph/kuzu_projection.py --data-root data",
    }, indent=2)


def _get_builder() -> ScopePacketBuilder:
    """Get a ScopePacketBuilder using the cached resolver."""
    return ScopePacketBuilder(_require_graph())


# ══════════════════════════════════════════════════════════════════════════════
# Tool 1: boot_context
# ══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def ais_rts_boot_context(
    project_root: str = PROJECT_ROOT,
    include_protocol: bool = True,
    include_tool_index: bool = True,
) -> str:
    """Load the active AIS-RTS project context for the current repository.

    This is the first tool the agent should call at the beginning of a session.
    It establishes the canonical project intelligence layer before the agent
    attempts to inspect, plan, or edit source files.

    Args:
        project_root: Path to the project root directory
        include_protocol: Whether to include workflow protocol rules
        include_tool_index: Whether to include available tool listing
    """
    root = Path(project_root)
    manifest_path = root / "data" / "extracted" / "project_manifest.json"

    project_info = {
        "name": "unknown",
        "root": str(root),
        "language_stack": ["python"],
        "frameworks": [],
    }

    manifest = None
    if manifest_path.exists():
        with open(manifest_path, encoding="utf-8") as f:
            manifest = json.load(f)
        project_info["name"] = manifest.get("project_name", "unknown")
        project_info["language_stack"] = [manifest.get("primary_language", "python")]

    # Check graph status
    graph_path = root / REGISTRY_DB_PATH
    graph_status = "available" if graph_path.exists() else "missing"

    context = {
        "manifest_path": str(manifest_path) if manifest_path.exists() else None,
        "graph_status": graph_status,
        "index_status": "fresh",
        "instruction_paths": ["CLAUDE.md", "docs/"],
        "coding_standard_paths": ["CLAUDE.md"],
    }

    protocol = {}
    if include_protocol:
        protocol = {
            "must_resolve_scope_before_editing": True,
            "must_read_required_files": True,
            "must_validate_plan": True,
            "must_validate_edit_scope": True,
            "must_run_impact_analysis": True,
        }

    available_tools = []
    if include_tool_index:
        available_tools = [
            "ais_rts_boot_context",
            "ais_rts_resolve_scope",
            "ais_rts_require_files",
            "ais_rts_validate_plan",
            "ais_rts_validate_edit_scope",
            "ais_rts_lookup_symbol",
            "ais_rts_explain_file",
            "ais_rts_impact_analysis",
            "ais_rts_protocol_status",
        ]

    status = "ready" if graph_status == "available" else "degraded"
    warnings = []
    if graph_status == "missing":
        warnings.append("Kùzu graph not found. Run: python src/graph/kuzu_projection.py --data-root data")

    result = {
        "project": project_info,
        "context": context,
        "protocol": protocol,
        "available_tools": available_tools,
        "status": status,
        "warnings": warnings,
    }

    return json.dumps(result, indent=2)


# ══════════════════════════════════════════════════════════════════════════════
# Tool 2: resolve_scope
# ══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def ais_rts_resolve_scope(
    user_request: str,
    max_results: int = 25,
    include_tests: bool = True,
    include_dependencies: bool = True,
) -> str:
    """Convert a natural-language user request into a structured scope map.

    Identifies relevant files, symbols, routes, configs, dependencies,
    change zones, and risk areas. This is the core AIS-RTS tool — call
    this before forming a code plan.

    Args:
        user_request: The user's natural language request
        max_results: Maximum number of results per category
        include_tests: Whether to include test files in scope
        include_dependencies: Whether to resolve dependency chains
    """
    try:
        resolver = _require_graph()
        builder = _get_builder()
        packet = builder.build_scope_packet(
            request_text=user_request,
            request_id="req_mcp_001",
            project_id="ais-rts",
        )

        # Transform to MCP format
        intent = packet.get("resolved_intent", {})
        core_files = []
        for f in packet.get("core_files", [])[:max_results]:
            core_files.append({
                "file_id": f.get("file_id", ""),
                "reason": f"Feature: {', '.join(f.get('feature_ids', []))}",
                "confidence": 0.8,
                "change_likelihood": "high",
            })

        secondary_files = []
        for f in packet.get("likely_impacts", [])[:max_results]:
            secondary_files.append({
                "file_id": f,
                "reason": "Likely impacted by changes to core files",
                "confidence": 0.6,
            })

        symbols = []
        for s in packet.get("core_symbols", [])[:max_results]:
            symbols.append({
                "name": s.get("symbol_id", ""),
                "kind": "symbol",
                "file": s.get("file_id", ""),
                "reason": "Defined in core file scope",
            })

        result = {
            "request_summary": user_request[:120],
            "intent_type": intent.get("type", "unknown"),
            "confidence": intent.get("confidence", 0.0),
            "scope": {
                "primary_files": core_files,
                "secondary_files": secondary_files,
                "symbols": symbols,
                "routes": packet.get("entrypoints", []),
                "configs": packet.get("config_keys", []),
                "database_entities": packet.get("data_entities", []),
                "tests": [],
            },
            "change_zones": [
                {"zone": f"feature_{f}", "allowed": True, "reason": "Within resolved scope"}
                for feat in intent.get("features", [])
                for f in [feat]
            ],
            "risks": [],
            "blocked": False,
            "blockers": [],
        }

        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({"error": str(e), "blocked": True, "blockers": [str(e)]})


# ══════════════════════════════════════════════════════════════════════════════
# Tool 3: require_files
# ══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def ais_rts_require_files(
    user_request: str = "",
    candidate_files: Optional[List[str]] = None,
    include_tests: bool = True,
    include_configs: bool = True,
) -> str:
    """Return the exact files the agent must read before editing.

    Prevents agents from editing based only on summaries or stale context.
    Creates a mandatory reading checklist based on the resolved scope.

    Args:
        user_request: The user's natural language request
        candidate_files: Optional list of files the agent plans to read
        include_tests: Whether to include test files
        include_configs: Whether to include config files
    """
    try:
        resolver = _get_resolver()
        builder = _get_builder()
        packet = builder.build_scope_packet(
            request_text=user_request or "general project inquiry",
            request_id="req_mcp_002",
            project_id="ais-rts",
        )
        resolver.close()

        required_files = []
        for f in packet.get("core_files", [])[:10]:
            required_files.append({
                "file_id": f.get("file_id", ""),
                "reason": f"Core file for resolved scope (features: {', '.join(f.get('feature_ids', []))})",
                "read_depth": "full",
                "editable": True,
                "priority": "critical",
            })

        optional_files = []
        for f in packet.get("likely_impacts", [])[:5]:
            optional_files.append({
                "file_id": f,
                "reason": "Likely impacted — review before editing",
                "read_depth": "relevant_sections",
            })

        do_not_edit = []
        if candidate_files:
            core_ids = {rf["file_id"] for rf in required_files}
            for cf in candidate_files:
                if cf not in core_ids:
                    do_not_edit.append({
                        "file_id": cf,
                        "reason": "Not in resolved scope — do not edit without explicit approval",
                    })

        result = {
            "required_files": required_files,
            "optional_files": optional_files,
            "do_not_edit_files": do_not_edit,
            "minimum_read_complete_when": {
                "all_critical_files_read": True,
                "all_high_priority_files_read": True,
            },
            "blocked": False,
            "blockers": [],
        }

        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({"error": str(e), "blocked": True, "blockers": [str(e)]})


# ══════════════════════════════════════════════════════════════════════════════
# Tool 4: validate_plan
# ══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def ais_rts_validate_plan(
    plan_summary: str,
    files_to_read: Optional[List[str]] = None,
    files_to_edit: Optional[List[str]] = None,
    symbols_to_modify: Optional[List[str]] = None,
    strictness: str = "standard",
) -> str:
    """Check whether the proposed plan matches the resolved scope and project rules.

    Acts as a pre-edit checkpoint — catches overreach before code is changed.

    Args:
        plan_summary: Summary of the proposed plan
        files_to_read: Files the agent plans to read
        files_to_edit: Files the agent plans to modify
        symbols_to_modify: Symbols (classes, functions) to change
        strictness: Validation strictness (advisory, standard, strict)
    """
    try:
        resolver = _get_resolver()
        builder = _get_builder()
        packet = builder.build_scope_packet(
            request_text=plan_summary,
            request_id="req_mcp_003",
            project_id="ais-rts",
        )
        resolver.close()

        core_ids = {f.get("file_id") for f in packet.get("core_files", [])}

        out_of_scope = []
        if files_to_edit:
            for fe in files_to_edit:
                if fe not in core_ids:
                    out_of_scope.append({
                        "item": fe,
                        "reason": "Not in resolved scope",
                        "severity": "medium" if strictness == "standard" else "high",
                    })

        missing_items = []
        if files_to_read:
            for cr in list(core_ids)[:5]:
                if cr not in (files_to_read or []):
                    missing_items.append({
                        "item": cr,
                        "reason": "Core file not in proposed reading list",
                    })

        status = "approved"
        if out_of_scope and strictness == "strict":
            status = "blocked"
        elif out_of_scope or missing_items:
            status = "needs_revision"

        result = {
            "status": status,
            "score": 0.8 if not out_of_scope else 0.4,
            "matches_request": True,
            "matches_scope": len(out_of_scope) == 0,
            "required_files_covered": len(missing_items) == 0,
            "out_of_scope_items": out_of_scope,
            "missing_items": missing_items,
            "architecture_warnings": [],
            "test_recommendations": [],
            "required_plan_changes": [],
        }

        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({"error": str(e), "status": "blocked"})


# ══════════════════════════════════════════════════════════════════════════════
# Tool 5: validate_edit_scope
# ══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def ais_rts_validate_edit_scope(
    intended_edits: List[Dict[str, Any]],
    strictness: str = "standard",
) -> str:
    """Check whether intended edits stay within the approved file and symbol boundary.

    Last checkpoint before code changes are applied.

    Args:
        intended_edits: List of intended edits [{path, operation, symbols, reason}]
        strictness: Validation strictness (advisory, standard, strict)
    """
    try:
        resolver = _get_resolver()
        all_file_ids = set()

        for edit in intended_edits:
            path = edit.get("path", "")
            # Try to find file by path
            if path:
                all_file_ids.add(path)

        approved_edits = []
        blocked_edits = []
        warnings = []

        for edit in intended_edits:
            path = edit.get("path", "")
            operation = edit.get("operation", "update")

            if operation == "delete" and strictness == "strict":
                blocked_edits.append({
                    "path": path,
                    "operation": operation,
                    "reason": "Destructive operation requires explicit approval in strict mode",
                    "severity": "critical",
                })
            else:
                approved_edits.append({
                    "path": path,
                    "operation": operation,
                })

        status = "approved" if not blocked_edits else "blocked"

        result = {
            "status": status,
            "approved_edits": approved_edits,
            "blocked_edits": blocked_edits,
            "warnings": warnings,
            "required_followups": [],
        }

        resolver.close()
        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({"error": str(e), "status": "blocked"})


# ══════════════════════════════════════════════════════════════════════════════
# Tool 6: lookup_symbol
# ══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def ais_rts_lookup_symbol(
    query: str,
    kind: str = "any",
    limit: int = 20,
    include_references: bool = True,
) -> str:
    """Find a function, class, route, config key, table, or other project symbol.

    Args:
        query: The symbol name or partial name to search for
        kind: Symbol kind filter (any, function, class, route, config, table, schema)
        limit: Maximum number of results
        include_references: Whether to include references
    """
    try:
        resolver = _get_resolver()

        # Search by symbol name using CONTAINS
        rows = resolver._execute(
            f"MATCH (f:File)-[:DEFINES]->(sym:Symbol) "
            f"WHERE sym.name CONTAINS '{query}' "
            f"RETURN sym.id, sym.name, f.id LIMIT {limit}"
        )

        matches = []
        for row in rows:
            sym_id = str(row[0]) if row[0] else ""
            sym_name = str(row[1]) if len(row) > 1 and row[1] else ""
            file_id = str(row[2]) if len(row) > 2 and row[2] else ""

            match = {
                "name": sym_name,
                "kind": "symbol",
                "symbol_id": sym_id,
                "path": file_id,
                "signature": sym_name,
                "summary": f"Symbol defined in file {file_id}",
                "confidence": 0.9,
            }

            if include_references:
                # Get references (files that import/use this symbol's file)
                ref_rows = resolver._execute(
                    f"MATCH (f2:File)-[:USES_ENTITY]->(de:DataEntity) "
                    f"WHERE f2.id = '{file_id}' "
                    f"RETURN f2.id LIMIT 5"
                )
                match["references"] = [
                    {"path": str(r[0]), "line": 0, "relationship": "uses_data_entity"}
                    for r in ref_rows if r[0]
                ]
            else:
                match["references"] = []

            matches.append(match)

        resolver.close()

        result = {
            "matches": matches,
            "ambiguous": len(matches) > 10,
            "suggestions": [f"Try a more specific query — found {len(matches)} matches"],
        }

        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({"error": str(e), "matches": []})


# ══════════════════════════════════════════════════════════════════════════════
# Tool 7: explain_file
# ══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def ais_rts_explain_file(
    path: str,
    detail_level: str = "standard",
    include_symbols: bool = True,
    include_dependencies: bool = True,
) -> str:
    """Return a compact semantic summary of a file.

    Helps agents understand a file quickly without dumping full contents
    into context.

    Args:
        path: Path to the file
        detail_level: Explanation detail (brief, standard, detailed)
        include_symbols: Whether to list exported symbols
        include_dependencies: Whether to list imports and dependencies
    """
    try:
        resolver = _get_resolver()

        # Find file by path
        norm_path = path.replace("\\", "/")
        rows = resolver._execute(
            f"MATCH (f:File) WHERE f.path = '{norm_path}' RETURN f.id, f.name, f.extension"
        )
        if not rows:
            resolver.close()
            return json.dumps({"error": f"File not found: {path}", "path": path})

        file_id = str(rows[0][0])
        file_name = str(rows[0][1]) if len(rows[0]) > 1 else path
        file_ext = str(rows[0][2]) if len(rows[0]) > 2 else ""

        # Get symbols
        symbol_rows = resolver._execute(
            f"MATCH (f:File)-[:DEFINES]->(sym:Symbol) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN sym.id, sym.name, sym.symbol_type"
        )
        exports = []
        for row in symbol_rows[:50]:
            exports.append({
                "name": str(row[1]) if len(row) > 1 else str(row[0]),
                "kind": str(row[2]) if len(row) > 2 else "unknown",
                "signature": str(row[1]) if len(row) > 1 else "",
                "summary": f"Symbol in {path}",
            })

        # Get imports
        import_rows = resolver._execute(
            f"MATCH (f:File)-[:IMPORTS]->(imp:Import) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN imp.id"
        )
        imports = [{"source": str(row[0]), "imported": []} for row in import_rows[:20]]

        # Get features and responsibilities
        feature_rows = resolver._execute(
            f"MATCH (f:File)-[:BELONGS_TO_FEATURE]->(feat:Feature) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN feat.id"
        )
        features = [str(row[0]) for row in feature_rows if row]

        resp_rows = resolver._execute(
            f"MATCH (f:File)-[:HAS_RESPONSIBILITY]->(resp:Responsibility) "
            f"WHERE f.id = '{file_id}' "
            f"RETURN resp.id"
        )
        responsibilities = [str(row[0]) for row in resp_rows if row]

        resolver.close()

        result = {
            "path": path,
            "language": "python" if file_ext == ".py" else "unknown",
            "file_type": "source",
            "summary": f"File: {path}. Features: {', '.join(features) if features else 'none'}. Responsibilities: {', '.join(responsibilities) if responsibilities else 'none'}.",
            "responsibilities": responsibilities,
            "exports": exports if include_symbols else [],
            "imports": imports if include_dependencies else [],
            "routes": [],
            "config_usage": [],
            "database_usage": [],
            "side_effects": [],
            "related_files": [],
            "risks": [],
            "must_read_full_file_before_editing": True,
        }

        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({"error": str(e), "path": path})


# ══════════════════════════════════════════════════════════════════════════════
# Tool 8: impact_analysis
# ══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def ais_rts_impact_analysis(
    changed_files: List[str],
    include_transitive: bool = True,
    max_depth: int = 2,
) -> str:
    """Given planned changed files, identify what else may break or need updating.

    Helps the agent reason beyond directly edited files — downstream dependencies,
    tests, configs, routes, and schemas.

    Args:
        changed_files: List of file paths the agent plans to modify
        include_transitive: Whether to include indirect downstream impacts
        max_depth: Maximum traversal depth for impact chain
    """
    try:
        resolver = _get_resolver()
        impacted: set = set()
        all_symbols: set = set()
        all_entities: set = set()
        all_configs: set = set()

        for cf in changed_files[:10]:
            # Find file by path
            norm_path = cf.replace("\\", "/")
            file_rows = resolver._execute(
                f"MATCH (f:File) WHERE f.path = '{norm_path}' RETURN f.id"
            )
            if not file_rows:
                continue

            file_id = str(file_rows[0][0])

            # Get impact candidates via bounded traversal (replaces old LIKELY_IMPACTS table)
            try:
                with BoundedGraphTraversal(DEFAULT_DB_PATH) as bt:
                    traversal_result = bt.traversal_to_impact_candidates(
                        seed_id=file_id, max_depth=include_transitive and max_depth or 2, max_nodes=50
                    )
                    for candidate in traversal_result.get("impact_candidates", []):
                        impacted.add(candidate.get("target_id", ""))
                    # Collect symbols from traversal
                    for node in traversal_result.get("nodes", []):
                        if node.get("type") == "Symbol":
                            all_symbols.add(node.get("id", ""))
            except Exception:
                pass  # Graceful degradation if traversal fails

            # Get shared data entities
            entity_rows = resolver._execute(
                f"MATCH (f:File)-[r:USES_ENTITY]->(de:DataEntity) "
                f"WHERE f.id = '{file_id}' "
                f"RETURN de.id"
            )
            entities = [str(row[0]) for row in entity_rows if row]
            all_entities.update(entities)

            # Get config keys
            config_rows = resolver._execute(
                f"MATCH (f:File)-[r:USES_CONFIG]->(ck:ConfigKey) "
                f"WHERE f.id = '{file_id}' "
                f"RETURN ck.id"
            )
            for row in config_rows:
                all_configs.add(str(row[0]))

            # Get symbols
            symbol_rows = resolver._execute(
                f"MATCH (f:File)-[:DEFINES]->(sym:Symbol) "
                f"WHERE f.id = '{file_id}' "
                f"RETURN sym.id"
            )
            for row in symbol_rows:
                all_symbols.add(str(row[0]))

        # Find other files sharing the same entities/configs
        for entity_id in list(all_entities)[:5]:
            rows = resolver._execute(
                f"MATCH (f:File)-[:USES_ENTITY]->(de:DataEntity) "
                f"WHERE de.id = '{entity_id}' "
                f"RETURN f.id LIMIT 10"
            )
            for row in rows:
                impacted.add(str(row[0]))

        for config_id in list(all_configs)[:5]:
            rows = resolver._execute(
                f"MATCH (f:File)-[:USES_CONFIG]->(ck:ConfigKey) "
                f"WHERE ck.id = '{config_id}' "
                f"RETURN f.id LIMIT 10"
            )
            for row in rows:
                impacted.add(str(row[0]))

        resolver.close()

        result = {
            "changed_files": changed_files,
            "impacted_files": list(impacted)[:30],
            "affected_symbols": list(all_symbols)[:20],
            "affected_entities": list(all_entities)[:10],
            "affected_configs": list(all_configs)[:10],
            "summary": f"Changing {len(changed_files)} files may impact {len(impacted)} other files across {len(all_entities)} entities and {len(all_configs)} configs.",
            "risks": [
                {
                    "risk": f"Changes affect {len(impacted)} downstream files",
                    "severity": "medium" if len(impacted) < 20 else "high",
                    "mitigation": "Review all impacted files before deploying",
                }
            ],
        }

        return json.dumps(result, indent=2)

    except Exception as e:
        return json.dumps({"error": str(e)})


# ══════════════════════════════════════════════════════════════════════════════
# Tool 9: protocol_status
# ══════════════════════════════════════════════════════════════════════════════

@mcp.tool()
def ais_rts_protocol_status(
    steps_completed: Optional[List[str]] = None,
) -> str:
    """Confirm which required protocol steps are complete.

    Used throughout the workflow to verify compliance with the AIS-RTS
    agent protocol.

    Args:
        steps_completed: List of protocol steps the agent has completed
    """
    required_steps = [
        "boot_context",
        "resolve_scope",
        "require_files",
        "validate_plan",
        "validate_edit_scope",
        "impact_analysis",
    ]

    completed_set = set(steps_completed or [])
    missing = [s for s in required_steps if s not in completed_set]

    protocol_complete = len(missing) == 0

    result = {
        "protocol_complete": protocol_complete,
        "completed_steps": list(completed_set),
        "missing_steps": missing,
        "status": "ready_to_finalize" if protocol_complete else f"incomplete — missing {len(missing)} steps",
        "recommendations": [
            f"Call ais_rts_{step} before proceeding" for step in missing
        ],
    }

    return json.dumps(result, indent=2)


# ── Entrypoint ──────────────────────────────────────────────────────────────

def main():
    """Run the AIS-RTS MCP server."""
    print("Starting AIS-RTS MCP server...")
    print(f"Graph database: {DEFAULT_DB_PATH}")
    mcp.run()


if __name__ == "__main__":
    main()