import { NextResponse } from "next/server";

const PYTHON = process.platform === "win32" ? "python" : "python3";
const PROJECT_ROOT = process.cwd(); // frontend/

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

function buildFallbackGraph(): GraphData {
  // Return a minimal graph when Kùzu isn't available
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

export async function GET(request: Request) {
  const { searchParams } = new URL(request.url);
  const limit = parseInt(searchParams.get("limit") || "100", 10);

  try {
    // Query the Kùzu graph via Python subprocess
    const queryScript = `
import json, sys
try:
    import kuzu
    db_path = "data/graph/ais_rts.kuzudb"
    db = kuzu.Database(db_path)
    conn = kuzu.Connection(db)

    nodes = []
    edges = []
    node_types = {}
    edge_types = {}

    # Get all node types
    tables_result = conn.execute("CALL show_tables() RETURN name")
    table_names = []
    while tables_result.has_next():
        row = tables_result.get_next()
        table_names.append(str(row[0]))

    for table in table_names:
        if table in ('BelongsTo', 'Contains', 'Defines', 'Imports', 'UsesConfig',
                      'UsesEntity', 'BindsTo', 'HasResponsibility', 'BelongsToFeature',
                      'HasSemantics', 'SymbolHasSemantics', 'LikelyImpacts',
                      'DependsOnFile', 'DependsOnPkg'):
            continue  # these are relationship tables, not node tables

        try:
            result = conn.execute(f"MATCH (n:{table}) RETURN n LIMIT ${limit}")
            count = 0
            while result.has_next() and count < ${limit}:
                row = result.get_next()
                node = row[0]
                node_id = str(node.get('id', ''))
                node_data = {
                    'id': node_id,
                    'label': node_id,
                    'type': table,
                }
                # Add type-specific labels
                if table == 'File':
                    node_data['fileType'] = str(node.get('extension', ''))
                    node_data['label'] = str(node.get('name', node_id))
                elif table == 'Symbol':
                    node_data['label'] = str(node.get('name', node_id))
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
        except Exception as e:
            node_types[table] = 0

    # Get relationships (sample)
    rel_types = [
        ('BelongsTo', 'BELONGS_TO'),
        ('Defines', 'DEFINES'),
        ('Imports', 'IMPORTS'),
        ('LikelyImpacts', 'LIKELY_IMPACTS'),
    ]
    for rel_table, rel_label in rel_types:
        try:
            result = conn.execute(f"MATCH (a)-[r:{rel_table}]->(b) RETURN a.id, b.id, r LIMIT 50")
            count = 0
            while result.has_next():
                row = result.get_next()
                src = str(row[0])
                tgt = str(row[1])
                edges.append({
                    'data': {
                        'id': f"{src}-{rel_label}-{tgt}",
                        'source': src,
                        'target': tgt,
                        'label': rel_label,
                    }
                })
                count += 1
            if count > 0:
                edge_types[rel_label] = count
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

    const { spawn } = await import("child_process");
    const { promisify } = await import("util");
    const execFile = promisify(
      (await import("child_process")).execFile
    );

    return new Promise<Response>((resolve) => {
      const proc = require("child_process").exec(
        `${PYTHON} -c ${JSON.stringify(queryScript)}`,
        {
          cwd: process.cwd().replace(/[\\/]frontend$/, ""),
          maxBuffer: 10 * 1024 * 1024,
          timeout: 15000,
        },
        (error: Error | null, stdout: string, stderr: string) => {
          if (error && !stdout) {
            console.error("Graph query error:", stderr);
            resolve(NextResponse.json(buildFallbackGraph()));
            return;
          }
          try {
            const data = JSON.parse(stdout.trim());
            if (data.error === "kuzu_not_installed") {
              resolve(
                NextResponse.json({
                  ...buildFallbackGraph(),
                  info: "Kùzu not installed. Install with: pip install kuzu",
                })
              );
            } else if (data.error) {
              resolve(NextResponse.json(buildFallbackGraph()));
            } else {
              resolve(NextResponse.json(data));
            }
          } catch {
            resolve(NextResponse.json(buildFallbackGraph()));
          }
        }
      );
    });
  } catch (error) {
    console.error("Graph API error:", error);
    return NextResponse.json(buildFallbackGraph());
  }
}