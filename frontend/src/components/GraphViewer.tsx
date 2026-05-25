"use client";

import { useState, useEffect, useCallback } from "react";
// @ts-ignore - react-cytoscapejs has no published @types
import CytoscapeComponent from "react-cytoscapejs";
import cytoscape from "cytoscape";
import { GitBranch, Loader2, RefreshCw } from "lucide-react";

interface GraphNode {
  data: {
    id: string;
    label: string;
    type: string;
    fileType?: string;
  };
}

interface GraphEdge {
  data: {
    id: string;
    source: string;
    target: string;
    label: string;
  };
}

interface GraphStats {
  totalNodes: number;
  totalEdges: number;
  nodeTypes: Record<string, number>;
  edgeTypes: Record<string, number>;
}

interface GraphData {
  nodes: GraphNode[];
  edges: GraphEdge[];
  stats: GraphStats;
  info?: string;
}

const NODE_COLORS: Record<string, string> = {
  File: "#3B82F6",        // blue
  Symbol: "#10B981",       // green
  Import: "#F59E0B",       // amber
  ConfigKey: "#8B5CF6",    // violet
  DataEntity: "#EF4444",   // red
  Endpoint: "#EC4899",     // pink
  Responsibility: "#06B6D4", // cyan
  Feature: "#F97316",      // orange
  FileSemantics: "#A3A3A3",
  SymbolSemantics: "#A3A3A3",
  ExternalDependency: "#78716C",
  Project: "#1E293B",
  Folder: "#64748B",
  Info: "#94A3B8",
};

const EDGE_LABELS: Record<string, string> = {
  BELONGS_TO: "in",
  CONTAINS: "has",
  DEFINES: "defines",
  IMPORTS: "imports",
  LIKELY_IMPACTS: "impacts",
  DEPENDS_ON_FILE: "depends on",
  USES_CONFIG: "config",
  USES_ENTITY: "entity",
  BINDS_TO: "binds",
  HAS_RESPONSIBILITY: "responsibility",
  BELONGS_TO_FEATURE: "feature",
};

const layout = {
  name: "cose",
  animate: true,
  animationDuration: 800,
  nodeRepulsion: () => 4000,
  idealEdgeLength: () => 100,
  gravity: 0.5,
  numIter: 1000,
  initialTemp: 200,
  coolingFactor: 0.95,
  minTemp: 1.0,
};

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const stylesheet: any[] = [
  {
    selector: "node",
    style: {
      label: "data(label)",
      "text-valign": "center",
      "text-halign": "center",
      "font-size": "9px",
      "text-wrap": "ellipsis",
      "text-max-width": "100px",
      color: "#1E293B",
      "background-color": "#E2E8F0",
      "border-width": 2,
      "border-color": "#CBD5E1",
      width: 40,
      height: 40,
      shape: "ellipse",
    },
  },
  {
    selector: "node[type = 'File']",
    style: {
      "background-color": NODE_COLORS.File,
      "border-color": NODE_COLORS.File,
      shape: "rectangle",
      width: 80,
      height: 30,
    },
  },
  {
    selector: "node[type = 'Symbol']",
    style: {
      "background-color": NODE_COLORS.Symbol,
      "border-color": NODE_COLORS.Symbol,
      width: 30,
      height: 30,
    },
  },
  {
    selector: "node[type = 'Import']",
    style: {
      "background-color": NODE_COLORS.Import,
      "border-color": NODE_COLORS.Import,
      width: 25,
      height: 25,
    },
  },
  {
    selector: "node[type = 'ConfigKey']",
    style: {
      "background-color": NODE_COLORS.ConfigKey,
      "border-color": NODE_COLORS.ConfigKey,
      shape: "diamond",
      width: 30,
      height: 30,
    },
  },
  {
    selector: "node[type = 'DataEntity']",
    style: {
      "background-color": NODE_COLORS.DataEntity,
      "border-color": NODE_COLORS.DataEntity,
      shape: "triangle",
      width: 30,
      height: 30,
    },
  },
  {
    selector: "node[type = 'Endpoint']",
    style: {
      "background-color": NODE_COLORS.Endpoint,
      "border-color": NODE_COLORS.Endpoint,
      shape: "pentagon",
      width: 35,
      height: 35,
    },
  },
  {
    selector: "node[type = 'Responsibility']",
    style: {
      "background-color": NODE_COLORS.Responsibility,
      "border-color": NODE_COLORS.Responsibility,
      width: 28,
      height: 28,
    },
  },
  {
    selector: "node[type = 'Feature']",
    style: {
      "background-color": NODE_COLORS.Feature,
      "border-color": NODE_COLORS.Feature,
      width: 32,
      height: 32,
    },
  },
  {
    selector: "node[type = 'Project']",
    style: {
      "background-color": NODE_COLORS.Project,
      "border-color": NODE_COLORS.Project,
      shape: "rectangle",
      width: 80,
      height: 40,
      "font-size": "11px",
      "font-weight": "bold",
    },
  },
  {
    selector: "node[type = 'Info']",
    style: {
      "background-color": NODE_COLORS.Info,
      "border-color": NODE_COLORS.Info,
      shape: "rectangle",
      width: 120,
      height: 35,
      "font-size": "10px",
    },
  },
  {
    selector: "node:selected",
    style: {
      "border-color": "#0F172A",
      "border-width": 3,
    },
  },
  {
    selector: "edge",
    style: {
      width: 1.5,
      "line-color": "#CBD5E1",
      "target-arrow-color": "#CBD5E1",
      "target-arrow-shape": "triangle",
      "arrow-scale": 0.8,
      "curve-style": "bezier",
      label: "data(label)",
      "font-size": "7px",
      color: "#94A3B8",
    },
  },
  {
    selector: "edge[label = 'DEFINES']",
    style: {
      "line-color": "#3B82F6",
      "target-arrow-color": "#3B82F6",
      width: 2,
    },
  },
  {
    selector: "edge[label = 'LIKELY_IMPACTS']",
    style: {
      "line-color": "#EF4444",
      "target-arrow-color": "#EF4444",
      "line-style": "dashed",
      width: 2,
    },
  },
  {
    selector: "edge[label = 'IMPORTS']",
    style: {
      "line-color": "#F59E0B",
      "target-arrow-color": "#F59E0B",
    },
  },
];

export default function GraphViewer() {
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode["data"] | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(false);
  // biome-ignore lint/correctness/noUnusedVariables: managed via Cytoscape ref
  const [cy, setCy] = useState<cytoscape.Core | null>(null);

  const fetchGraph = useCallback(async () => {
    try {
      const res = await fetch("/api/ais-rts/graph?limit=200");
      const data: GraphData = await res.json();
      setGraphData(data);
      setError(null);
    } catch (err) {
      setError("Failed to load graph data");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchGraph();
  }, [fetchGraph]);

  // Auto-refresh (real-time polling — Phase 22B)
  useEffect(() => {
    if (!autoRefresh) return;
    const interval = setInterval(fetchGraph, 10000); // every 10s
    return () => clearInterval(interval);
  }, [autoRefresh, fetchGraph]);

  const handleNodeClick = useCallback((evt: cytoscape.EventObject) => {
    const node = evt.target;
    setSelectedNode(node.data());
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-6 h-6 text-brand-600 animate-spin" />
        <span className="ml-2 text-slate-500">Loading graph...</span>
      </div>
    );
  }

  if (error && !graphData) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-slate-400">
        <GitBranch className="w-8 h-8 mb-2" />
        <p>{error}</p>
        <button onClick={fetchGraph} className="mt-2 text-sm text-brand-600 hover:underline">
          Retry
        </button>
      </div>
    );
  }

  if (!graphData || graphData.nodes.length <= 2) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-slate-400">
        <GitBranch className="w-8 h-8 mb-2" />
        <p>No graph data available</p>
        {graphData?.info && <p className="text-xs mt-1">{graphData.info}</p>}
        <p className="text-xs mt-2 text-slate-300">
          Run <code className="bg-slate-100 px-1 rounded">ais-rts project</code> to build the Kùzu graph
        </p>
        <button onClick={fetchGraph} className="mt-3 text-sm text-brand-600 hover:underline">
          Refresh
        </button>
      </div>
    );
  }

  const elements = [
    ...graphData.nodes.map((n) => ({
      data: { ...n.data },
      classes: n.data.type,
    })),
    ...graphData.edges.map((e) => ({
      data: { ...e.data },
    })),
  ];

  return (
    <div className="flex flex-col lg:flex-row gap-4">
      {/* Legend & Controls */}
      <div className="w-full lg:w-64 shrink-0 space-y-4">
        <div className="bg-white rounded-lg border p-4">
          <div className="flex items-center justify-between mb-3">
            <h4 className="text-sm font-semibold text-slate-700">Graph</h4>
            <button
              onClick={() => fetchGraph()}
              className="p-1 hover:bg-slate-100 rounded"
              title="Refresh"
            >
              <RefreshCw className="w-4 h-4 text-slate-400" />
            </button>
          </div>

          {/* Stats */}
          <div className="text-xs text-slate-500 space-y-1 mb-3">
            <p>{graphData.stats.totalNodes} nodes • {graphData.stats.totalEdges} edges</p>
            <div className="flex flex-wrap gap-1 mt-1">
              {Object.entries(graphData.stats.nodeTypes).map(([type, count]) => (
                <span
                  key={type}
                  className="px-1.5 py-0.5 rounded text-white text-[10px]"
                  style={{ backgroundColor: NODE_COLORS[type] || "#94A3B8" }}
                >
                  {type} ({count})
                </span>
              ))}
            </div>
          </div>

          {/* Auto-refresh toggle */}
          <label className="flex items-center gap-2 text-xs text-slate-500 cursor-pointer">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="rounded"
            />
            Auto-refresh (10s)
          </label>
        </div>

        {/* Selected node info */}
        {selectedNode && (
          <div className="bg-white rounded-lg border p-4">
            <h4 className="text-sm font-semibold text-slate-700 mb-2">Selected Node</h4>
            <dl className="text-xs text-slate-500 space-y-1">
              <div>
                <dt className="text-slate-400">Type</dt>
                <dd className="font-medium text-slate-700">{selectedNode.type}</dd>
              </div>
              <div>
                <dt className="text-slate-400">Label</dt>
                <dd className="font-medium text-slate-700 truncate" title={selectedNode.label}>
                  {selectedNode.label}
                </dd>
              </div>
              <div>
                <dt className="text-slate-400">ID</dt>
                <dd className="text-[10px] text-slate-400 truncate" title={selectedNode.id}>
                  {selectedNode.id}
                </dd>
              </div>
              {selectedNode.fileType && (
                <div>
                  <dt className="text-slate-400">Subtype</dt>
                  <dd className="font-medium text-slate-700">{selectedNode.fileType}</dd>
                </div>
              )}
            </dl>
          </div>
        )}

        {/* Legend */}
        <div className="bg-white rounded-lg border p-4">
          <h4 className="text-sm font-semibold text-slate-700 mb-2">Legend</h4>
          <div className="text-xs space-y-1.5">
            {[
              ["File", "Rectangle", NODE_COLORS.File],
              ["Symbol", "Circle", NODE_COLORS.Symbol],
              ["Config", "Diamond", NODE_COLORS.ConfigKey],
              ["Entity", "Triangle", NODE_COLORS.DataEntity],
              ["Endpoint", "Pentagon", NODE_COLORS.Endpoint],
              ["Import", "Circle (s)", NODE_COLORS.Import],
              ["Feature", "Circle", NODE_COLORS.Feature],
              ["Responsibility", "Circle", NODE_COLORS.Responsibility],
            ].map(([type, shape, color]) => (
              <div key={type} className="flex items-center gap-2">
                <span
                  className="inline-block w-3 h-3 rounded-full border"
                  style={{ backgroundColor: color, borderColor: color }}
                />
                <span className="text-slate-600">{type}</span>
              </div>
            ))}
            <div className="border-t pt-1.5 mt-1.5 space-y-1">
              <div className="flex items-center gap-2">
                <span className="inline-block w-4 h-0.5 bg-blue-500" />
                <span className="text-slate-500">defines</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="inline-block w-4 h-0.5 bg-red-500" style={{ borderStyle: "dashed", borderBottom: "2px dashed #EF4444" }} />
                <span className="text-slate-500">impacts</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="inline-block w-4 h-0.5 bg-amber-500" />
                <span className="text-slate-500">imports</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Cytoscape canvas */}
      <div className="flex-1 bg-white border rounded-lg overflow-hidden" style={{ minHeight: "500px" }}>
        <CytoscapeComponent
          elements={elements}
          stylesheet={stylesheet}
          layout={layout}
          style={{ width: "100%", height: "600px" }}
          cy={(cy: cytoscape.Core) => {
            setCy(cy);
            cy.on("tap", "node", handleNodeClick);
            cy.on("tap", (evt: cytoscape.EventObject) => {
              if (evt.target === cy) {
                setSelectedNode(null);
              }
            });
          }}
          pan={{ x: 100, y: 100 }}
          zoom={0.8}
          minZoom={0.2}
          maxZoom={3}
          className="w-full h-full"
        />
      </div>
    </div>
  );
}