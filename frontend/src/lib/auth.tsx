"use client";

import { createContext, useContext, useState, useCallback, type ReactNode } from "react";
import { useRouter } from "next/navigation";

interface AuthUser {
  phone: string;
  role: "Admin" | "User";
  sessionStart: number;
}

interface AuthContextType {
  user: AuthUser | null;
  login: (phone: string, code: string) => Promise<boolean>;
  logout: () => void;
  isAuthenticated: boolean;
}

const AuthContext = createContext<AuthContextType | null>(null);

const MOCK_CODES: Record<string, { code: string; role: "Admin" | "User" }> = {
  "15555555555": { code: "123456", role: "Admin" },
  "15555555556": { code: "123456", role: "User" },
};

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const router = useRouter();

  const login = useCallback(async (phone: string, code: string): Promise<boolean> => {
    const mock = MOCK_CODES[phone];
    if (!mock || mock.code !== code) return false;
    setUser({ phone, role: mock.role, sessionStart: Date.now() });
    router.push("/");
    return true;
  }, [router]);

  const logout = useCallback(() => {
    setUser(null);
    router.push("/login");
  }, [router]);

  return (
    <AuthContext.Provider value={{ user, login, logout, isAuthenticated: !!user }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

export function validatePhone(phone: string): boolean {
  return /^1?\d{10,11}$/.test(phone.replace(/\D/g, ""));
}