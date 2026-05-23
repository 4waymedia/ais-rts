"use client";

import { Bell, LogOut, User } from "lucide-react";

export function Header() {
  return (
    <header className="h-14 border-b bg-white flex items-center justify-between px-6">
      <div className="text-sm text-slate-500">
        <span className="text-slate-700 font-medium">Project:</span> ais-rts
      </div>
      <div className="flex items-center gap-4">
        <button className="p-2 rounded-lg hover:bg-slate-100">
          <Bell className="w-4 h-4 text-slate-400" />
        </button>
        <button className="flex items-center gap-2 p-2 rounded-lg hover:bg-slate-100 text-sm text-slate-600">
          <User className="w-4 h-4" />
          Admin
        </button>
        <button className="p-2 rounded-lg hover:bg-red-50 text-slate-400 hover:text-red-500">
          <LogOut className="w-4 h-4" />
        </button>
      </div>
    </header>
  );
}