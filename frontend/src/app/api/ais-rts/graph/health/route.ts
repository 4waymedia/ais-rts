import { NextResponse } from "next/server";

// Kùzu database path (must match kuzu_projection.py default)
const PYTHON = process.platform === "win32" ? "python" : "python3";
const DB_PATH = ".ais-rts/data/graph/graph.kuzudb";

const NODE_TYPES = [
  "Project", "Folder", "File", "Symbol", "Import",
  "ConfigKey", "DataEntity", "Endpoint", "Responsibility",
  "Feature", "FileSemantics", "SymbolSemantics",
  "ExternalDependency", "ConfigUsage", "DataEntityUsage",
];

const RELATIONSHIP_TYPES = [
  "CONTAINS", "FOLDER_CONTAINS", "BELONGS_TO",
  "DEFINES", "IMPORTS", "USES_CONFIG", "USES_ENTITY",
  "BINDS_TO", "HAS_RESPONSIBILITY", "BELONGS_TO_FEATURE",
  "HAS_SEMANTICS", "SYMBOL_HAS_SEMANTICS",
  "DEPENDS_ON_PKG", "DEPENDS_ON_FILE",
];

const RELATIONSHIP_TABLE_SET = new Set(RELATIONSHIP_TYPES);

function runPythonScript(script: string, timeout = 15000): Promise<string> {
  return new Promise((resolve, reject) => {
    const { exec } = require("child_process");
    const cwd = process.cwd().replace(/[\\/]frontend$/, "");
    exec(
      `${PYTHON} -c ${JSON.stringify(script)}`,
      { cwd, maxBuffer: 10 * 1024 * 1024, timeout },
      (error: Error | null, stdout: string, _stderr: string) => {
        if (error && !stdout) {
          reject(new Error(_stderr || error.message));
        } else {
          resolve(stdout.trim());
        }
      }
    );
  });
}

export async function GET() {
  try {
    const healthScript = `
import json, sys, os
try:
    import kuzu
    db_path = ${JSON.stringify(DB_PATH)}

    expected_nodes = ${JSON.stringify(NODE_TYPES)}
    expected_rels = ${JSON.stringify(RELATIONSHIP_TYPES)}
    rel_table_set = ${JSON.stringify([...RELATIONSHIP_TABLE_SET])}

    result = {
        'database_path': db_path,
        'exists': os.path.exists(db_path),
        'node_tables': {},
        'relationship_tables': {},
        'missing_expected_tables': [],
        'unexpected_tables': [],
    }

    if not os.path.exists(db_path):
        result['missing_expected_tables'] = expected_nodes + expected_rels
        print(json.dumps(result))
        sys.exit(0)

    db = kuzu.Database(db_path)
    conn = kuzu.Connection(db)

    tables_result = conn.execute("CALL show_tables() RETURN name")
    actual_tables = set()
    while tables_result.has_next():
        row = tables_result.get_next()
        actual_tables.add(str(row[0]))

    for table in expected_nodes:
        if table in actual_tables:
            try:
                cnt_result = conn.execute(f"MATCH (n:{table}) RETURN count(n) AS c")
                if cnt_result.has_next():
                    row = cnt_result.get_next()
                    result['node_tables'][table] = int(row[0])
            except Exception:
                result['node_tables'][table] = -1
        else:
            result['missing_expected_tables'].append(table)

    for table in expected_rels:
        if table in actual_tables:
            try:
                cnt_result = conn.execute(f"MATCH ()-[r:{table}]->() RETURN count(r) AS c")
                if cnt_result.has_next():
                    row = cnt_result.get_next()
                    result['relationship_tables'][table] = int(row[0])
            except Exception:
                result['relationship_tables'][table] = -1
        else:
            result['missing_expected_tables'].append(table)

    all_expected = set(expected_nodes) | set(expected_rels)
    for table in actual_tables:
        if table not in all_expected:
            result['unexpected_tables'].append(table)

    conn.close()
    db.close()
    print(json.dumps(result))
except ImportError:
    print(json.dumps({'error': 'kuzu_not_installed'}))
except Exception as e:
    print(json.dumps({'error': str(e)}))
`;

    const stdout = await runPythonScript(healthScript);

    try {
      const data = JSON.parse(stdout);
      if (data.error === "kuzu_not_installed") {
        return NextResponse.json({
          database_path: DB_PATH,
          exists: false,
          error: "Kùzu not installed",
        });
      }
      return NextResponse.json(data);
    } catch {
      return NextResponse.json({
        database_path: DB_PATH,
        exists: false,
        error: "Failed to parse health check output",
      });
    }
  } catch (error) {
    console.error("Health check error:", error);
    return NextResponse.json({
      database_path: DB_PATH,
      exists: false,
      error: String(error),
    });
  }
}