import { NextResponse } from "next/server";

// ═══════════════════════════════════════════════════════════════════════════
// Bounded Traversal API — query-time impact analysis
// Replaces massive stored LIKELY_IMPACTS with computed, explainable results
// ═══════════════════════════════════════════════════════════════════════════

const PYTHON = process.platform === "win32" ? "python" : "python3";
const DB_PATH = ".ais-rts/data/graph/graph.kuzudb";

// Default edge allowlist (mirrors src/scope/traversal.py DEFAULT_EDGE_ALLOWLIST)
const DEFAULT_EDGE_ALLOWLIST = [
  "DEFINES",
  "IMPORTS",
  "USES_CONFIG",
  "USES_ENTITY",
  "BINDS_TO",
  "DEPENDS_ON_FILE",
  "HAS_RESPONSIBILITY",
  "BELONGS_TO_FEATURE",
];

const EXPANDED_EDGE_ALLOWLIST = [
  "DEFINES", "IMPORTS", "USES_CONFIG", "USES_ENTITY",
  "BINDS_TO", "DEPENDS_ON_FILE", "DEPENDS_ON_PKG",
  "HAS_RESPONSIBILITY", "BELONGS_TO_FEATURE",
  "HAS_SEMANTICS", "SYMBOL_HAS_SEMANTICS",
  "BELONGS_TO", "CONTAINS",
];

const DEFAULT_STOP_CONDITIONS = [
  "external_dependency", "vendor", "node_modules",
  "__pycache__", ".venv", "venv", "site-packages",
  "dist-packages", ".git", "migrations", "test_fixture",
];

function runPythonScript(script: string, timeout = 30000): Promise<string> {
  return new Promise((resolve, reject) => {
    const { exec } = require("child_process");
    const cwd = process.cwd().replace(/[\\/]frontend$/, "");
    exec(
      `${PYTHON} -c ${JSON.stringify(script)}`,
      { cwd, maxBuffer: 10 * 1024 * 1024, timeout },
      (error: Error | null, stdout: string, stderr: string) => {
        if (error && !stdout) {
          reject(new Error(stderr || error.message));
        } else {
          resolve(stdout.trim());
        }
      }
    );
  });
}

/**
 * GET /api/ais-rts/traverse?seed=file_xxx&depth=3&nodes=150&direction=both&impact=true
 *
 * Query params:
 *   seed      (required) - Starting node ID (file_id, symbol_id, etc.)
 *   depth     (optional) - Max traversal depth (default: 3)
 *   nodes     (optional) - Max nodes to visit (default: 150)
 *   direction (optional) - "forward", "reverse", or "both" (default: "both")
 *   expanded  (optional) - Use expanded edge allowlist (default: false)
 *   impact    (optional) - Return ranked impact candidates (default: false)
 */
export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const seed = searchParams.get("seed");
  const depth = parseInt(searchParams.get("depth") || "3", 10);
  const maxNodes = parseInt(searchParams.get("nodes") || "150", 10);
  const direction = searchParams.get("direction") || "both";
  const expanded = searchParams.get("expanded") === "true";
  const impact = searchParams.get("impact") === "true";

  if (!seed) {
    return NextResponse.json({ error: "Missing required parameter: seed" }, { status: 400 });
  }

  const edgeAllowlist = expanded ? EXPANDED_EDGE_ALLOWLIST : DEFAULT_EDGE_ALLOWLIST;

  try {
    const traverseScript = `
import json, sys, os
try:
    import kuzu
    from collections import deque

    db_path = ${JSON.stringify(DB_PATH)}
    if not os.path.exists(db_path):
        print(json.dumps({'error': 'db_not_found', 'path': db_path}))
        sys.exit(0)

    db = kuzu.Database(db_path)
    conn = kuzu.Connection(db)

    seed_id = ${JSON.stringify(seed)}
    max_depth = ${JSON.stringify(depth)}
    max_nodes = ${JSON.stringify(maxNodes)}
    direction = ${JSON.stringify(direction)}
    edge_allowlist = set(${JSON.stringify(edgeAllowlist)})
    stop_set = set(${JSON.stringify(DEFAULT_STOP_CONDITIONS)})

    NODE_TYPES = ${JSON.stringify([
        "Project", "Folder", "File", "Symbol", "Import",
        "ConfigKey", "DataEntity", "Endpoint", "Responsibility",
        "Feature", "FileSemantics", "SymbolSemantics",
        "ExternalDependency", "ConfigUsage", "DataEntityUsage",
    ])}

    def escape(s):
        return str(s).replace("'", "''").replace("\\\\", "\\\\\\\\")

    def execute(query):
        result = conn.execute(query)
        rows = []
        while result.has_next():
            rows.append(result.get_next())
        return rows

    def get_node_type(nid):
        for nt in NODE_TYPES:
            r = execute(f"MATCH (n:{nt} {{id: '{escape(nid)}'}}) RETURN n.id LIMIT 1")
            if r:
                return nt
        return None

    def get_node_label(nid, ntype):
        if ntype == 'File':
            r = execute(f"MATCH (n:File {{id: '{escape(nid)}'}}) RETURN n.name LIMIT 1")
            return str(r[0][0]) if r else nid
        if ntype == 'Symbol':
            r = execute(f"MATCH (n:Symbol {{id: '{escape(nid)}'}}) RETURN n.name LIMIT 1")
            return str(r[0][0]) if r else nid
        return nid

    def should_stop(nid, ntype):
        nid_lower = nid.lower()
        for cond in stop_set:
            if cond in nid_lower:
                return True
        if ntype == 'ExternalDependency':
            return True
        if ntype in ('FileSemantics', 'SymbolSemantics'):
            return True
        if ntype == 'File':
            r = execute(f"MATCH (n:File {{id: '{escape(nid)}'}}) RETURN n.path LIMIT 1")
            if r and r[0][0]:
                p = str(r[0][0]).lower()
                for cond in stop_set:
                    if cond in p:
                        return True
        return False

    # Resolve seed node
    seed_type = get_node_type(seed_id)
    if seed_type is None:
        print(json.dumps({'error': f'Seed node not found: {seed_id}'}))
        sys.exit(0)

    seed_label = get_node_label(seed_id, seed_type)

    nodes_out = [{'id': seed_id, 'type': seed_type, 'label': seed_label, 'depth': 0}]
    edges_out = []
    paths_out = []

    visited = {seed_id}
    queue = deque()
    queue.append((seed_id, seed_type, 0, [seed_id], []))
    visited_count = 1
    max_depth_reached = 0
    truncated = False

    while queue:
        current_id, current_type, current_depth, path_nodes, path_edges = queue.popleft()

        if current_depth >= max_depth:
            continue
        if visited_count >= max_nodes:
            truncated = True
            break

        next_depth = current_depth + 1
        neighbor_batches = []

        # Forward
        if direction in ('forward', 'both'):
            for et in sorted(edge_allowlist):
                try:
                    rows = execute(
                        f"MATCH (a {{id: '{escape(current_id)}'}})-[r:{et}]->(b) "
                        f"RETURN b.id, COALESCE(b.name, b.id) as label, labels(b) "
                        f"LIMIT 50"
                    )
                    for row in rows:
                        nid = str(row[0])
                        nlabel = str(row[1]) if row[1] else nid
                        ntype = str(row[2][0]) if row[2] else 'Unknown'
                        neighbor_batches.append((nid, ntype, nlabel, et, 'forward'))
                except Exception:
                    pass

        # Reverse
        if direction in ('reverse', 'both'):
            for et in sorted(edge_allowlist):
                try:
                    rows = execute(
                        f"MATCH (a)-[r:{et}]->(b {{id: '{escape(current_id)}'}}) "
                        f"RETURN a.id, COALESCE(a.name, a.id) as label, labels(a) "
                        f"LIMIT 50"
                    )
                    for row in rows:
                        nid = str(row[0])
                        nlabel = str(row[1]) if row[1] else nid
                        ntype = str(row[2][0]) if row[2] else 'Unknown'
                        neighbor_batches.append((nid, ntype, nlabel, et, 'reverse'))
                except Exception:
                    pass

        for nid, ntype, nlabel, et, edir in neighbor_batches:
            if nid in visited:
                continue
            if should_stop(nid, ntype):
                continue
            if visited_count >= max_nodes:
                truncated = True
                break

            visited.add(nid)
            visited_count += 1
            max_depth_reached = max(max_depth_reached, next_depth)

            nodes_out.append({
                'id': nid, 'type': ntype, 'label': nlabel, 'depth': next_depth
            })
            edges_out.append({
                'source': current_id if edir == 'forward' else nid,
                'target': nid if edir == 'forward' else current_id,
                'label': et,
                'direction': edir,
            })

            new_path_nodes = path_nodes + [nid]
            new_path_edges = path_edges + [et]
            confidence = 1.0 if edir == 'forward' else 0.85
            confidence = max(0.3, confidence - (next_depth * 0.1))
            paths_out.append({
                'nodes': new_path_nodes,
                'edges': new_path_edges,
                'depth': next_depth,
                'confidence': round(confidence, 2),
            })

            queue.append((nid, ntype, next_depth, new_path_nodes, new_path_edges))

        if truncated:
            break

    result = {
        'seed': seed_id,
        'nodes': nodes_out,
        'edges': edges_out,
        'paths': paths_out,
        'truncated': truncated,
        'visited_count': visited_count,
        'max_depth_reached': max_depth_reached,
        'traversal_config': {
            'max_depth': max_depth,
            'max_nodes': max_nodes,
            'direction': direction,
            'edge_allowlist': sorted(edge_allowlist),
            'stop_conditions': sorted(stop_set),
        },
    }

    # If impact mode: return ranked impact candidates
    if ${JSON.stringify(impact)}:
        file_nodes = [
            n for n in nodes_out
            if n['type'] == 'File' and n['id'] != seed_id
        ]
        # Rank by depth, then by number of paths leading to the node
        def rank_key(n):
            path_count = sum(1 for p in paths_out if p['nodes'][-1] == n['id'])
            return (n['depth'], -path_count)

        file_nodes.sort(key=rank_key)
        impact_result = {
            'seed': seed_id,
            'impact_candidates': [
                {
                    'file_id': n['id'],
                    'label': n['label'],
                    'depth': n['depth'],
                    'paths_to': [
                        p for p in paths_out if p['nodes'][-1] == n['id']
                    ][:3],
                }
                for n in file_nodes[:20]
            ],
            'total_impacted_files': len(file_nodes),
            'truncated': truncated,
            'max_depth_reached': max_depth_reached,
            'traversal_config': result['traversal_config'],
        }
        print(json.dumps(impact_result))
    else:
        print(json.dumps(result))

    conn.close()
    db.close()

except ImportError:
    print(json.dumps({'error': 'kuzu_not_installed'}))
except Exception as e:
    print(json.dumps({'error': str(e)}))
`;

    const stdout = await runPythonScript(traverseScript, 30000);

    try {
      const data = JSON.parse(stdout);
      if (data.error === "kuzu_not_installed") {
        return NextResponse.json(
          { error: "Kùzu not installed. Install with: pip install kuzu" },
          { status: 500 }
        );
      }
      if (data.error === "db_not_found") {
        return NextResponse.json(
          { error: `Database not found at: ${data.path}`, path: data.path },
          { status: 404 }
        );
      }
      if (data.error) {
        return NextResponse.json({ error: data.error }, { status: 500 });
      }
      return NextResponse.json(data);
    } catch {
      return NextResponse.json(
        { error: "Failed to parse traversal output" },
        { status: 500 }
      );
    }
  } catch (error) {
    console.error("Traversal API error:", error);
    return NextResponse.json({ error: String(error) }, { status: 500 });
  }
}