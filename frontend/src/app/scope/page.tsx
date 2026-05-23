"use client";

import { useState } from "react";
import { Search, FileText, AlertCircle, Loader2 } from "lucide-react";

interface ScopeResult {
  request_summary: string;
  intent_type: string;
  confidence: number;
  scope: { primary_files: any[]; secondary_files: any[] };
}

export default function ScopeExplorerPage() {
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<ScopeResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleSearch = async () => {
    if (!query.trim()) return;
    setLoading(true);
    setError("");
    try {
      const res = await fetch(`/api/ais-rts/scope?q=${encodeURIComponent(query)}`);
      const data = await res.json();
      setResult(data);
    } catch {
      setError("Failed to resolve scope. Is AIS-RTS server running?");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-slate-800">Scope Explorer</h2>
      <p className="text-slate-500">Enter a natural language request to find relevant files and symbols.</p>

      <div className="flex gap-3">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSearch()}
          placeholder="e.g., refactor the auth layer..."
          className="flex-1 px-4 py-2.5 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
        />
        <button
          onClick={handleSearch}
          disabled={loading}
          className="px-6 py-2.5 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50 flex items-center gap-2"
        >
          {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
          Resolve
        </button>
      </div>

      {error && (
        <div className="flex items-center gap-2 text-amber-600 bg-amber-50 border border-amber-200 rounded-lg p-4">
          <AlertCircle className="w-4 h-4" />
          {error}
        </div>
      )}

      {result && (
        <div className="bg-white rounded-xl shadow-sm border p-6 space-y-4">
          <div>
            <p className="text-sm text-slate-500">Request</p>
            <p className="font-medium">{result.request_summary || query}</p>
            <p className="text-xs text-slate-400 mt-1">
              Intent: {result.intent_type} (confidence: {result.confidence ?? "N/A"})
            </p>
          </div>
          <div>
            <p className="text-sm text-slate-500 font-medium mb-2">
              Primary Files ({result.scope?.primary_files?.length ?? 0})
            </p>
            <div className="space-y-2">
              {result.scope?.primary_files?.map((f: any, i: number) => (
                <div key={i} className="flex items-center gap-2 text-sm text-slate-700">
                  <FileText className="w-3.5 h-3.5 text-brand-500" />
                  <code className="text-xs bg-slate-100 px-2 py-0.5 rounded">{f.file_id || f.path || "unknown"}</code>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}