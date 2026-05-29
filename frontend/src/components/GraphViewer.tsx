"use client";

import { useState, useEffect, useCallback } from "react";
// @ts-ignore - react-cytoscapejs has no published @types
import CytoscapeComponent from "react-cytoscapejs";
import cytoscape from "cytoscape";
import { GitBranch, Loader2, RefreshCw, Filter, Route, Eye, EyeOff } from "lucide-react";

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
    direction?: string;  // "forward" | "reverse" (traversal results)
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

interface TraversalPath {
  nodes: string[];
  edges: string[];
  depth: number;
  confidence: number;
}

interface TraversalResult {
  seed: string;
  impact_candidates?: {
    file_id: string;
    label: string;
    depth: number;
    paths_to: TraversalPath[];
  }[];
  nodes: { id: string; type: string; label: string; depth: number }[];
  edges: { source: string; target: string; label: string; direction: string }[];
  paths: TraversalPath[];
  truncated: boolean;
  visited_count: number;
  max_depth_reached: number;
}

const NODE_COLORS: Record<string, string> = {
  File: "#3B82F6",
  Symbol: "#10B981",
  Import: "#F59E0B",
  ConfigKey: "#8B5CF6",
  DataEntity: "#EF4444",
  Endpoint: "#EC4899",
  Responsibility: "#06B6D4",
  Feature: "#F97316",
  FileSemantics: "#A3A3A3",
  SymbolSemantics: "#A3A3A3",
  ExternalDependency: "#78716C",
  Project: "#1E293B",
  Folder: "#64748B",
  Info: "#94A3B8",
  ConfigUsage: "#7C3AED",
  DataEntityUsage: "#DC2626",
};

// Edge colors by type — each of the 15 stored relationships + LIKELY_IMPACTS
const EDGE_COLORS: Record<string, string> = {
  CONTAINS: "#64748B",
  FOLDER_CONTAINS: "#64748B",
  BELONGS_TO: "#94A3B8",
  DEFINES: "#3B82F6",
  IMPORTS: "#F59E0B",
  USES_CONFIG: "#8B5CF6",
  USES_ENTITY: "#EF4444",
  BINDS_TO: "#EC4899",
  HAS_RESPONSIBILITY: "#06B6D4",
  BELONGS_TO_FEATURE: "#F97316",
  HAS_SEMANTICS: "#A3A3A3",
  SYMBOL_HAS_SEMANTICS: "#A3A3A3",
  DEPENDS_ON_PKG: "#78716C",
  DEPENDS_ON_FILE: "#1E293B",
  CALLS: "#10B981",
  LIKELY_IMPACTS: "#EF4444",
};

const EDGE_STYLES: Record<string, { dash: boolean; width: number }> = {
  CONTAINS: { dash: false, width: 1 },
  FOLDER_CONTAINS: { dash: false, width: 1 },
  BELONGS_TO: { dash: false, width: 1 },
  DEFINES: { dash: false, width: 2 },
  IMPORTS: { dash: false, width: 1.5 },
  USES_CONFIG: { dash: false, width: 1.5 },
  USES_ENTITY: { dash: false, width: 1.5 },
  BINDS_TO: { dash: false, width: 1.5 },
  HAS_RESPONSIBILITY: { dash: false, width: 1 },
  BELONGS_TO_FEATURE: { dash: false, width: 1 },
  HAS_SEMANTICS: { dash: true, width: 1 },
  SYMBOL_HAS_SEMANTICS: { dash: true, width: 1 },
  DEPENDS_ON_PKG: { dash: true, width: 1 },
  DEPENDS_ON_FILE: { dash: true, width: 1.5 },
  CALLS: { dash: false, width: 2 },
  LIKELY_IMPACTS: { dash: true, width: 2 },
};

const EDGE_LABELS: Record<string, string> = {
  CONTAINS: "contains",
  FOLDER_CONTAINS: "contains",
  BELONGS_TO: "in",
  DEFINES: "defines",
  IMPORTS: "imports",
  USES_CONFIG: "config",
  USES_ENTITY: "entity",
  BINDS_TO: "binds",
  HAS_RESPONSIBILITY: "responsibility",
  BELONGS_TO_FEATURE: "feature",
  HAS_SEMANTICS: "semantics",
  SYMBOL_HAS_SEMANTICS: "sym-semantics",
  DEPENDS_ON_PKG: "pkg-dep",
  DEPENDS_ON_FILE: "depends",
  CALLS: "calls",
  LIKELY_IMPACTS: "impacts",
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

// ── Build dynamic stylesheet from edge colors/styles ────────────────────────
function buildStylesheet(visibleEdgeTypes: Set<string>) {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const baseStyles: any[] = [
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
    // Node type styles
    { selector: "node[type = 'File']", style: { "background-color": NODE_COLORS.File, "border-color": NODE_COLORS.File, shape: "rectangle", width: 80, height: 30 } },
    { selector: "node[type = 'Symbol']", style: { "background-color": NODE_COLORS.Symbol, "border-color": NODE_COLORS.Symbol, width: 30, height: 30 } },
    { selector: "node[type = 'Import']", style: { "background-color": NODE_COLORS.Import, "border-color": NODE_COLORS.Import, width: 25, height: 25 } },
    { selector: "node[type = 'ConfigKey']", style: { "background-color": NODE_COLORS.ConfigKey, "border-color": NODE_COLORS.ConfigKey, shape: "diamond", width: 30, height: 30 } },
    { selector: "node[type = 'DataEntity']", style: { "background-color": NODE_COLORS.DataEntity, "border-color": NODE_COLORS.DataEntity, shape: "triangle", width: 30, height: 30 } },
    { selector: "node[type = 'Endpoint']", style: { "background-color": NODE_COLORS.Endpoint, "border-color": NODE_COLORS.Endpoint, shape: "pentagon", width: 35, height: 35 } },
    { selector: "node[type = 'Responsibility']", style: { "background-color": NODE_COLORS.Responsibility, "border-color": NODE_COLORS.Responsibility, width: 28, height: 28 } },
    { selector: "node[type = 'Feature']", style: { "background-color": NODE_COLORS.Feature, "border-color": NODE_COLORS.Feature, width: 32, height: 32 } },
    { selector: "node[type = 'Project']", style: { "background-color": NODE_COLORS.Project, "border-color": NODE_COLORS.Project, shape: "rectangle", width: 80, height: 40, "font-size": "11px", "font-weight": "bold" } },
    { selector: "node[type = 'Info']", style: { "background-color": NODE_COLORS.Info, "border-color": NODE_COLORS.Info, shape: "rectangle", width: 120, height: 35, "font-size": "10px" } },
    { selector: "node:selected", style: { "border-color": "#0F172A", "border-width": 3 } },
    // Default edge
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
    // Hidden edges
    { selector: "edge.hidden", style: { display: "none" } },
    // Traversal result edge styling
    {
      selector: "edge[?traversal]",
      style: {
        "line-style": "dotted",
        width: 2,
        "line-color": "#E11D48",
        "target-arrow-color": "#E11D48",
      },
    },
  ];

  // Per-edge-type styles — only include visible types
  Object.entries(EDGE_COLORS).forEach(([edgeType, color]) => {
    const style = EDGE_STYLES[edgeType];
    if (!style) return;
    const edgeStyle: Record<string, unknown> = {
      "line-color": color,
      "target-arrow-color": color,
      width: style.width,
    };
    if (style.dash) {
      edgeStyle["line-style"] = "dashed";
    }
    if (visibleEdgeTypes.has(edgeType)) {
      edgeStyle["display"] = "element";
    } else {
      edgeStyle["display"] = "none";
    }
    baseStyles.push({ selector: `edge[label = '${edgeType}']`, style: edgeStyle });
  });

  return baseStyles;
}

// ── Component ───────────────────────────────────────────────────────────────

export default function GraphViewer() {
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedNode, setSelectedNode] = useState<GraphNode["data"] | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [cy, setCy] = useState<cytoscape.Core | null>(null);

  // Sprint 4: Edge filters + traversal
  const [visibleEdgeTypes, setVisibleEdgeTypes] = useState<Set<string>>(
    new Set(Object.keys(EDGE_COLORS))
  );
  const [showFilters, setShowFilters] = useState(false);
  const [traversalResult, setTraversalResult] = useState<TraversalResult | null>(null);
  const [traversalLoading, setTraversalLoading] = useState(false);
  const [traversalDepth, setTraversalDepth] = useState(3);
  const [showTraversalPaths, setShowTraversalPaths] = useState(false);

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

  useEffect(() => {
    if (!autoRefresh) return;
    const interval = setInterval(fetchGraph, 10000);
    return () => clearInterval(interval);
  }, [autoRefresh, fetchGraph]);

  const handleNodeClick = useCallback((evt: cytoscape.EventObject) => {
    const node = evt.target;
    setSelectedNode(node.data());
  }, []);

  // Sprint 4: Toggle edge type visibility
  const toggleEdgeType = (edgeType: string) => {
    setVisibleEdgeTypes((prev) => {
      const next = new Set(prev);
      if (next.has(edgeType)) {
        next.delete(edgeType);
      } else {
        next.add(edgeType);
      }
      return next;
    });
  };

  const toggleAllEdges = (visible: boolean) => {
    if (visible) {
      setVisibleEdgeTypes(new Set(Object.keys(EDGE_COLORS)));
    } else {
      setVisibleEdgeTypes(new Set());
    }
  };

  // Sprint 4: Fetch traversal results for the selected node
  const fetchTraversal = useCallback(async (nodeId: string) => {
    setTraversalLoading(true);
    try {
      const res = await fetch(
        `/api/ais-rts/traverse?seed=${encodeURIComponent(nodeId)}&depth=${traversalDepth}&impact=true`
      );
      const data = await res.json();
      if (!data.error) {
        setTraversalResult(data);
      }
    } catch {
      // silently fail traversal
    } finally {
      setTraversalLoading(false);
    }
  }, [traversalDepth]);

  // Auto-fetch traversal when a node is selected
  useEffect(() => {
    if (selectedNode) {
      fetchTraversal(selectedNode.id);
    } else {
      setTraversalResult(null);
    }
  }, [selectedNode, fetchTraversal]);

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
        <button onClick={fetchGraph} className="mt-2 text-sm text-brand-600 hover:underline">Retry</button>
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
        <button onClick={fetchGraph} className="mt-3 text-sm text-brand-600 hover:underline">Refresh</button>
      </div>
    );
  }

  const stylesheet = buildStylesheet(visibleEdgeTypes);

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
      {/* Sidebar */}
      <div className="w-full lg:w-72 shrink-0 space-y-4">
        {/* Graph Controls */}
        <div className="bg-white rounded-lg border p-4">
          <div className="flex items-center justify-between mb-3">
            <h4 className="text-sm font-semibold text-slate-700">Graph</h4>
            <button onClick={() => fetchGraph()} className="p-1 hover:bg-slate-100 rounded" title="Refresh">
              <RefreshCw className="w-4 h-4 text-slate-400" />
            </button>
          </div>

          <div className="text-xs text-slate-500 space-y-1 mb-3">
            <p>{graphData.stats.totalNodes} nodes • {graphData.stats.totalEdges} edges</p>
            <div className="flex flex-wrap gap-1 mt-1">
              {Object.entries(graphData.stats.nodeTypes).map(([type, count]) => (
                <span key={type} className="px-1.5 py-0.5 rounded text-white text-[10px]"
                  style={{ backgroundColor: NODE_COLORS[type] || "#94A3B8" }}>
                  {type} ({count})
                </span>
              ))}
            </div>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-500 cursor-pointer mb-2">
            <input type="checkbox" checked={autoRefresh} onChange={(e) => setAutoRefresh(e.target.checked)} className="rounded" />
            Auto-refresh (10s)
          </label>
        </div>

        {/* Edge Filters */}
        <div className="bg-white rounded-lg border p-4">
          <div className="flex items-center justify-between mb-2">
            <button onClick={() => setShowFilters(!showFilters)}
              className="flex items-center gap-1 text-xs font-semibold text-slate-700 hover:text-slate-900">
              <Filter className="w-3 h-3" />
              Edge Filters ({visibleEdgeTypes.size}/{Object.keys(EDGE_COLORS).length})
            </button>
            <div className="flex gap-1">
              <button onClick={() => toggleAllEdges(true)} className="text-[10px] text-slate-400 hover:text-slate-600" title="Show all">
                <Eye className="w-3 h-3" />
              </button>
              <button onClick={() => toggleAllEdges(false)} className="text-[10px] text-slate-400 hover:text-slate-600" title="Hide all">
                <EyeOff className="w-3 h-3" />
              </button>
            </div>
          </div>
          {showFilters && (
            <div className="text-[10px] space-y-1 max-h-60 overflow-y-auto">
              {Object.entries(EDGE_COLORS).map(([edgeType, color]) => (
                <label key={edgeType} className="flex items-center gap-1.5 cursor-pointer hover:bg-slate-50 px-1 py-0.5 rounded">
                  <input type="checkbox" checked={visibleEdgeTypes.has(edgeType)}
                    onChange={() => toggleEdgeType(edgeType)} className="rounded" />
                  <span className="inline-block w-3 h-0.5 rounded" style={{ backgroundColor: color }} />
                  <span className="text-slate-600">{EDGE_LABELS[edgeType] || edgeType}</span>
                </label>
              ))}
            </div>
          )}
        </div>

        {/* Selected Node */}
        {selectedNode && (
          <div className="bg-white rounded-lg border p-4">
            <h4 className="text-sm font-semibold text-slate-700 mb-2">Selected Node</h4>
            <dl className="text-xs text-slate-500 space-y-1">
              <div><dt className="text-slate-400">Type</dt><dd className="font-medium text-slate-700">{selectedNode.type}</dd></div>
              <div><dt className="text-slate-400">Label</dt><dd className="font-medium text-slate-700 truncate" title={selectedNode.label}>{selectedNode.label}</dd></div>
              <div><dt className="text-slate-400">ID</dt><dd className="text-[10px] text-slate-400 truncate" title={selectedNode.id}>{selectedNode.id}</dd></div>
              {selectedNode.fileType && (
                <div><dt className="text-slate-400">Subtype</dt><dd className="font-medium text-slate-700">{selectedNode.fileType}</dd></div>
              )}
            </dl>
          </div>
        )}

        {/* Traversal / Impact Analysis */}
        {selectedNode && (
          <div className="bg-white rounded-lg border p-4">
            <div className="flex items-center justify-between mb-2">
              <h4 className="text-sm font-semibold text-slate-700 flex items-center gap-1">
                <Route className="w-3 h-3" /> Impact
              </h4>
              <select
                value={traversalDepth}
                onChange={(e) => setTraversalDepth(Number(e.target.value))}
                className="text-[10px] border rounded px-1 py-0.5"
              >
                <option value={1}>Depth 1</option>
                <option value={2}>Depth 2</option>
                <option value={3}>Depth 3</option>
                <option value={4}>Depth 4</option>
              </select>
            </div>
            {traversalLoading ? (
              <div className="flex items-center gap-1 text-xs text-slate-400">
                <Loader2 className="w-3 h-3 animate-spin" /> Traversing...
              </div>
            ) : traversalResult?.impact_candidates ? (
              <div className="text-[10px] space-y-1.5 max-h-60 overflow-y-auto">
                <p className="text-slate-400 mb-1">
                  {traversalResult.impact_candidates.length} files impacted
                  {traversalResult.truncated ? " (truncated)" : ""}
                </p>
                {traversalResult.impact_candidates.slice(0, 10).map((c) => (
                  <div key={c.file_id} className="border-t pt-1">
                    <div className="flex items-center justify-between">
                      <span className="text-slate-700 font-medium truncate" title={c.label}>{c.label}</span>
                      <span className="text-slate-400 ml-1">d{c.depth}</span>
                    </div>
                    {c.paths_to.length > 0 && (
                      <button
                        onClick={() => setShowTraversalPaths(!showTraversalPaths)}
                        className="text-brand-500 hover:underline mt-0.5"
                      >
                        {showTraversalPaths ? "hide" : "show"} paths ({c.paths_to.length})
                      </button>
                    )}
                    {showTraversalPaths && c.paths_to.slice(0, 2).map((p, i) => (
                      <div key={i} className="text-slate-400 mt-0.5 pl-2 border-l-2 border-brand-200">
                        <span className="text-slate-500">{p.edges.join(" → ")}</span>
                        <span className="ml-1">({Math.round(p.confidence * 100)}%)</span>
                      </div>
                    ))}
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-[10px] text-slate-400">Click a node to see impact</p>
            )}
          </div>
        )}

        {/* Legend */}
        <div className="bg-white rounded-lg border p-4">
          <h4 className="text-sm font-semibold text-slate-700 mb-2">Legend</h4>
          <div className="text-xs space-y-1.5">
            <div className="text-[10px] text-slate-400 mb-1">Nodes</div>
            {[
              ["File", "Rectangle", NODE_COLORS.File],
              ["Symbol", "Circle", NODE_COLORS.Symbol],
              ["Config", "Diamond", NODE_COLORS.ConfigKey],
              ["Entity", "Triangle", NODE_COLORS.DataEntity],
              ["Endpoint", "Pentagon", NODE_COLORS.Endpoint],
              ["Import", "Circle (s)", NODE_COLORS.Import],
              ["Feature", "Circle", NODE_COLORS.Feature],
              ["Responsibility", "Circle", NODE_COLORS.Responsibility],
            ].map(([type, _shape, color]) => (
              <div key={type} className="flex items-center gap-2">
                <span className="inline-block w-3 h-3 rounded-full border" style={{ backgroundColor: color, borderColor: color }} />
                <span className="text-slate-600">{type}</span>
              </div>
            ))}
            <div className="border-t pt-1.5 mt-1.5 space-y-1">
              <div className="text-[10px] text-slate-400 mb-1">Edges</div>
              {[
                ["DEFINES", EDGE_COLORS.DEFINES],
                ["IMPORTS", EDGE_COLORS.IMPORTS],
                ["CALLS", EDGE_COLORS.CALLS],
                ["USES_CONFIG", EDGE_COLORS.USES_CONFIG],
                ["USES_ENTITY", EDGE_COLORS.USES_ENTITY],
                ["BINDS_TO", EDGE_COLORS.BINDS_TO],
                ["DEPENDS_ON_FILE", EDGE_COLORS.DEPENDS_ON_FILE],
                ["LIKELY_IMPACTS", EDGE_COLORS.LIKELY_IMPACTS],
              ].map(([label, color]) => (
                <div key={label} className="flex items-center gap-2">
                  <span className="inline-block w-4 h-0.5 rounded" style={{ backgroundColor: color }} />
                  <span className="text-slate-500">{EDGE_LABELS[label] || label}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Cytoscape Canvas */}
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