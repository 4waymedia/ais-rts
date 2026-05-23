"use client";

import { useState } from "react";
import { Users, Mail, Shield, Check } from "lucide-react";

const mockUsers = [
  { id: 1, email: "admin@ais-rts.dev", role: "Admin", verified: true },
  { id: 2, email: "developer@example.com", role: "User", verified: false },
];

export default function UsersPage() {
  const [users] = useState(mockUsers);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-2xl font-bold text-slate-800">User Management</h2>
        <button className="px-4 py-2 bg-brand-600 text-white rounded-lg text-sm font-medium hover:bg-brand-700">
          + Add User
        </button>
      </div>
      <p className="text-slate-500">Manage AIS-RTS platform users and their access.</p>

      <div className="bg-white rounded-xl shadow-sm border">
        <table className="w-full">
          <thead className="border-b">
            <tr className="text-left text-sm text-slate-500">
              <th className="px-6 py-3 font-medium">Email</th>
              <th className="px-6 py-3 font-medium">Role</th>
              <th className="px-6 py-3 font-medium">Status</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className="border-b last:border-0 text-sm">
                <td className="px-6 py-3">{u.email}</td>
                <td className="px-6 py-3">{u.role}</td>
                <td className="px-6 py-3">
                  {u.verified ? (
                    <span className="inline-flex items-center gap-1 text-green-600 text-xs font-medium">
                      <Check className="w-3 h-3" /> Verified
                    </span>
                  ) : (
                    <span className="text-amber-600 text-xs">Pending</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}