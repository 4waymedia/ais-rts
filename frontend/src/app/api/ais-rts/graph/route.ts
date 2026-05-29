import { NextResponse } from "next/server";

// ═══════════════════════════════════════════════════════════════════════════
// Canonical Graph Registry (mirrors src/graph/graph_registry.py)
// ═══════════════════════════════════════════════════════════════════════════

const PYTHON = process.platform === "win32" ? "python" : "python3";

// Kùzu database path (must match kuzu_projection.py default)
const DB_PATH = ".ais-rts/data/graph/graph.kuzudb";

// All node tables in the Kùzu graph
const NODE_TYPES = [
  "Project",
  "Folder",
  "File",
  "Symbol",
  "Import",
  "ConfigKey",
  "DataEntity",
  "Endpoint",
  "Responsibility",
  "Feature",
  "FileSemantics",
  "SymbolSemantics",
  "ExternalDependency",
  "ConfigUsage",
  "DataEntityUsage",
];

// All relationship tables in the Kùzu graph (stored factual edges)
const RELATIONSHIP_TYPES = [
  "CONTAINS",
  "FOLDER_CONTAINS",
  "BELONGS_TO",
  "DEFINES",
  "IMPORTS",
  "USES_CONFIG",
  "USES_ENTITY",
  "BINDS_TO",
  "HAS_RESPONSIBILITY",
  "BELONGS_TO_FEATURE",
  "HAS_SEMANTICS",
  "SYMBOL_HAS_SEMANTICS",
  "DEPENDS_ON_PKG",
  "DEPENDS_ON_FILE",
  "CALLS",
];

// Relationship types that should NOT be treated as node tables
const RELATIONSHIP_TABLE_SET = new Set(RELATIONSHIP_TYPES);

// Display labels for node type-specific rendering
const NODE_LABEL_MAP: Record<string, string> = {
  File: "name",
  Symbol: "name",
  Import: "id",
  ConfigKey: "id",
  DataEntity: "id",
  Endpoint: "id",
  Responsibility: "id",
  Feature: "id",
  FileSemantics: "id",
  SymbolSemantics: "id",
  ExternalDependency: "id",
  Project: "id",
  Folder: "id",
  Info: "id",
};

interface GraphNode {
  data: {
    id: string;
    label: string;
    type: string;
    parent?: string;
    fileType?: string;
  };
  classes?: string;
}

interface GraphEdge {
  data: {
    id: string;
    source: string;
    target: string;
    label: string;
  };
}

interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: {
    totalNodes: number;
    totalEdges: number;
    nodeTypes: Record<string, number>;
    edgeTypes: Record<string, number>;
  };
}

// ── Helpers ─────────────────────────────────────────────────────────────────

function buildFallbackGraph(): GraphData {
  return {
    nodes: [
      { data: { id: "info", label: "No graph data", type: "Info" } },
      {
        data: {
          id: "hint",
          label: "Run ais-rts project to build the graph",
          type: "Info",
        },
      },
    ],
    edges: [],
    stats: { totalNodes: 2, totalEdges: 0, nodeTypes: { Info: 2 }, edgeTypes: {} },
  };
}

function runPythonScript(script: string, timeout = 15000): Promise<string> {
  return new Promise((resolve, reject) => {
    const { exec } = require("child_process");
    // Resolve project root (strip /frontend suffix)
    const cwd = process.cwd().replace(/[\\/]frontend$/, "");
    const proc = exec(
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

// ── Route Handlers ──────────────────────────────────────────────────────────

/**
 * GET /api/ais-rts/graph?limit=200
 * Returns full graph data (nodes + edges + stats)
 */
export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const limit = parseInt(searchParams.get("limit") || "200", 10);

  try {
    const queryScript = `
import json, sys
import os
try:
    import kuzu
    db_path = ${JSON.stringify(DB_PATH)}
    if not os.path.exists(db_path):
        print(json.dumps({'error': 'db_not_found', 'path': db_path}))
        sys.exit(0)

    db = kuzu.Database(db_path)
    conn = kuzu.Connection(db)

    nodes = []
    edges = []
    node_types = {}
    edge_types = {}

    # Get all tables in the database
    tables_result = conn.execute("CALL show_tables() RETURN name")
    table_names = []
    while tables_result.has_next():
        row = tables_result.get_next()
        table_names.append(str(row[0]))

    # Known relationship table names (must match TypeScript RELATIONSHIP_TYPES)
    rel_table_set = ${JSON.stringify([...RELATIONSHIP_TABLE_SET])}

    # Query node tables
    for table in table_names:
        if table in rel_table_set:
            continue  # skip relationship tables

        try:
            result = conn.execute(f"MATCH (n:{table}) RETURN n LIMIT ${JSON.stringify(limit)}")
            count = 0
            while result.has_next() and count < ${JSON.stringify(limit)}:
                row = result.get_next()
                node = row[0]
                node_id = str(node.get('id', ''))
                label_prop = ${JSON.stringify(NODE_LABEL_MAP)}.get(table, 'id')

                node_data = {
                    'id': node_id,
                    'label': str(node.get(label_prop, node_id)),
                    'type': table,
                }

                # Add type-specific hints for the frontend
                if table == 'File':
                    node_data['fileType'] = str(node.get('extension', ''))
                elif table == 'Symbol':
                    node_data['fileType'] = str(node.get('symbol_type', ''))
                elif table == 'Endpoint':
                    node_data['fileType'] = 'endpoint'
                elif table == 'ConfigKey':
                    node_data['fileType'] = 'config'
                elif table == 'DataEntity':
                    node_data['fileType'] = 'entity'

                nodes.append({'data': node_data})
                count += 1

            if count > 0:
                node_types[table] = count
        except Exception:
            node_types[table] = 0

    # Query ALL relationship tables
    for rel_table in rel_table_set:
        if rel_table not in table_names:
            continue  # table not projected (e.g., empty data)
        try:
            result = conn.execute(
                f"MATCH (a)-[r:{rel_table}]->(b) RETURN a.id, b.id, r LIMIT 50"
            )
            count = 0
            while result.has_next():
                row = result.get_next()
                src = str(row[0])
                tgt = str(row[1])
                edges.append({
                    'data': {
                        'id': f"{src}-{rel_table}-{tgt}-{count}",
                        'source': src,
                        'target': tgt,
                        'label': rel_table,
                    }
                })
                count += 1
            if count > 0:
                edge_types[rel_table] = count
        except Exception:
            pass

    conn.close()
    db.close()

    output = {
        'nodes': nodes,
        'edges': edges,
        'stats': {
            'totalNodes': len(nodes),
            'totalEdges': len(edges),
            'nodeTypes': node_types,
            'edgeTypes': edge_types,
        }
    }
    print(json.dumps(output))
except ImportError:
    print(json.dumps({'error': 'kuzu_not_installed'}))
except Exception as e:
    print(json.dumps({'error': str(e)}))
`;

    const stdout = await runPythonScript(queryScript);

    try {
      const data = JSON.parse(stdout);
      if (data.error === "kuzu_not_installed") {
        return NextResponse.json({
          ...buildFallbackGraph(),
          info: "Kùzu not installed. Install with: pip install kuzu",
        });
      }
      if (data.error === "db_not_found") {
        return NextResponse.json({
          ...buildFallbackGraph(),
          info: `Database not found at: ${data.path}`,
        });
      }
      if (data.error) {
        console.error("Graph query error:", data.error);
        return NextResponse.json(buildFallbackGraph());
      }
      return NextResponse.json(data);
    } catch {
      return NextResponse.json(buildFallbackGraph());
    }
  } catch (error) {
    console.error("Graph API error:", error);
    return NextResponse.json(buildFallbackGraph());
  }
}

