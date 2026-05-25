"use client";

import GraphViewer from "@/components/GraphViewer";

export default function GraphPage() {
  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-2xl font-bold text-slate-800">Graph Viewer</h2>
          <p className="text-sm text-slate-500 mt-1">
            Interactive Kùzu graph visualization — click nodes for details, drag to pan, scroll to zoom
          </p>
        </div>
      </div>
      <GraphViewer />
    </div>
  );
}