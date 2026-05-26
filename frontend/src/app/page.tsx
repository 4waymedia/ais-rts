"use client";

import { useState, useEffect } from "react";
import { FileText, GitBranch, Search, AlertTriangle, Plus, Activity, BarChart3, FolderOpen, RefreshCw } from "lucide-react";

interface ProjectStats {
  id: string;
  name: string;
  files: number;
  symbols: number;
  endpoints: number;
  entities: number;
  status: "active" | "idle" | "error";
  lastScan: string;
}

const MOCK_PROJECTS: ProjectStats[] = [
  {
    id: "ais-rts",
    name: "AIS-RTS",
    files: 48,
    symbols: 299,
    endpoints: 12,
    entities: 97,
    status: "active",
    lastScan: "2026-05-23 14:00",
  },
  {
    id: "sample-basic",
    name: "Sample Basic API",
    files: 7,
    symbols: 18,
    endpoints: 5,
    entities: 2,
    status: "active",
    lastScan: "2026-05-23 13:45",
  },
  {
    id: "legacy-app",
    name: "Legacy App",
    files: 142,
    symbols: 1203,
    endpoints: 34,
    entities: 28,
    status: "idle",
    lastScan: "2026-05-20 09:15",
  },
];

const statusColors: Record<string, string> = {
  active: "bg-green-100 text-green-700",
  idle: "bg-slate-100 text-slate-500",
  error: "bg-red-100 text-red-700",
};

export default function DashboardPage() {
  const [projects] = useState<ProjectStats[]>(MOCK_PROJECTS);
  const [selectedProject, setSelectedProject] = useState<string>("ais-rts");
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [lastRefresh, setLastRefresh] = useState<Date | null>(null);

  // Auto-refresh polling (Phase 22B — real-time updates)
  useEffect(() => {
    if (!autoRefresh) return;
    const interval = setInterval(() => {
      setLastRefresh(new Date());
      // In production, this would re-fetch from an API endpoint
    }, 10000);
    return () => clearInterval(interval);
  }, [autoRefresh]);

  const active = projects.find((p) => p.id === selectedProject) ?? projects[0];
  const totals = projects.reduce(
    (acc, p) => ({
      files: acc.files + p.files,
      symbols: acc.symbols + p.symbols,
      endpoints: acc.endpoints + p.endpoints,
      entities: acc.entities + p.entities,
    }),
    { files: 0, symbols: 0, endpoints: 0, entities: 0 }
  );

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold text-slate-800">Dashboard</h2>
        <div className="flex items-center gap-3">
          {/* Real-time polling status */}
          <label className="flex items-center gap-2 text-xs text-slate-500 cursor-pointer bg-white border rounded-lg px-3 py-1.5">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="rounded"
            />
            <RefreshCw className={`w-3.5 h-3.5 ${autoRefresh ? "text-green-500 animate-spin" : "text-slate-300"}`} />
            {autoRefresh
              ? `Live (${lastRefresh?.toLocaleTimeString() || "..."})`
              : "Auto-refresh"}
          </label>
          <button className="px-4 py-2 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 flex items-center gap-2">
            <Plus className="w-4 h-4" />
            Add Project
          </button>
        </div>
      </div>

      {/* Project selector */}
      <div className="flex gap-2 flex-wrap">
        {projects.map((p) => (
          <button
            key={p.id}
            onClick={() => setSelectedProject(p.id)}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
              selectedProject === p.id
                ? "bg-brand-600 text-white"
                : "bg-white border text-slate-600 hover:bg-slate-50"
            }`}
          >
            <span className="flex items-center gap-2">
              <span className={`w-2 h-2 rounded-full ${statusColors[p.status].split(" ")[0]}`} />
              {p.name}
            </span>
          </button>
        ))}
      </div>

      {/* Project-specific stats */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: "Files", value: active.files, icon: FileText, color: "text-blue-600 bg-blue-50" },
          { label: "Symbols", value: active.symbols, icon: GitBranch, color: "text-green-600 bg-green-50" },
          { label: "Endpoints", value: active.endpoints, icon: Search, color: "text-purple-600 bg-purple-50" },
          { label: "Entities", value: active.entities, icon: AlertTriangle, color: "text-amber-600 bg-amber-50" },
        ].map((card) => (
          <div key={card.label} className="bg-white rounded-xl shadow-sm border p-5 flex items-center gap-4">
            <div className={`p-3 rounded-lg ${card.color}`}>
              <card.icon className="w-5 h-5" />
            </div>
            <div>
              <p className="text-sm text-slate-500">{card.label}</p>
              <p className="text-2xl font-bold text-slate-800">{card.value}</p>
            </div>
          </div>
        ))}
      </div>

      {/* Project detail row */}
      <div className="bg-white rounded-xl shadow-sm border p-5">
        <div className="flex items-center gap-3 mb-4">
          <FolderOpen className="w-5 h-5 text-brand-600" />
          <h3 className="font-semibold text-slate-800">{active.name}</h3>
          <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${statusColors[active.status]}`}>
            {active.status}
          </span>
          <span className="text-xs text-slate-400 ml-auto">Last scan: {active.lastScan}</span>
        </div>
        <div className="grid grid-cols-4 gap-4 text-center">
          {[
            { label: "Files", value: active.files, pct: ((active.files / totals.files) * 100).toFixed(0) },
            { label: "Symbols", value: active.symbols, pct: ((active.symbols / totals.symbols) * 100).toFixed(0) },
            { label: "Endpoints", value: active.endpoints, pct: ((active.endpoints / totals.endpoints) * 100).toFixed(0) },
            { label: "Entities", value: active.entities, pct: ((active.entities / totals.entities) * 100).toFixed(0) },
          ].map((item) => (
            <div key={item.label}>
              <p className="text-2xl font-bold text-slate-800">{item.value}</p>
              <p className="text-xs text-slate-500">{item.label}</p>
              <div className="mt-2 h-1.5 bg-slate-100 rounded-full overflow-hidden">
                <div className="h-full bg-brand-500 rounded-full" style={{ width: `${item.pct}%` }} />
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* All projects overview */}
      <div>
        <h3 className="text-sm font-semibold text-slate-500 uppercase tracking-wide mb-3">All Projects</h3>
        <div className="bg-white rounded-xl shadow-sm border overflow-hidden">
          <table className="w-full text-sm">
            <thead className="bg-slate-50 border-b">
              <tr className="text-left text-slate-500">
                <th className="px-6 py-3 font-medium">Project</th>
                <th className="px-6 py-3 font-medium">Status</th>
                <th className="px-6 py-3 font-medium">Files</th>
                <th className="px-6 py-3 font-medium">Symbols</th>
                <th className="px-6 py-3 font-medium">Last Scan</th>
              </tr>
            </thead>
            <tbody>
              {projects.map((p) => (
                <tr
                  key={p.id}
                  onClick={() => setSelectedProject(p.id)}
                  className={`border-b last:border-0 cursor-pointer hover:bg-slate-50 transition-colors ${
                    selectedProject === p.id ? "bg-brand-50" : ""
                  }`}
                >
                  <td className="px-6 py-3 font-medium text-slate-700">{p.name}</td>
                  <td className="px-6 py-3">
                    <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${statusColors[p.status]}`}>
                      {p.status}
                    </span>
                  </td>
                  <td className="px-6 py-3 text-slate-600">{p.files}</td>
                  <td className="px-6 py-3 text-slate-600">{p.symbols}</td>
                  <td className="px-6 py-3 text-slate-400 text-xs">{p.lastScan}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}