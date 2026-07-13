import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import api from "@/api/client";

export type AdminRole = "owner" | "admin" | "viewer";

type AdminSession = {
  id: number;
  username: string;
  role: AdminRole;
};

type AuthContextValue = {
  admin: AdminSession | null;
  loading: boolean;
  isViewer: boolean;
  canWrite: boolean;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

const VIEWER_PATHS = new Set(["/", "/orders"]);

export function canAccessPath(role: AdminRole, path: string): boolean {
  if (role === "viewer") {
    return VIEWER_PATHS.has(path);
  }
  return true;
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [admin, setAdmin] = useState<AdminSession | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    const token = localStorage.getItem("token");
    if (!token) {
      setAdmin(null);
      setLoading(false);
      return;
    }
    try {
      const { data } = await api.get<AdminSession>("/auth/me");
      setAdmin(data);
    } catch {
      localStorage.removeItem("token");
      setAdmin(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const value = useMemo(
    () => ({
      admin,
      loading,
      isViewer: admin?.role === "viewer",
      canWrite: admin ? admin.role !== "viewer" : false,
      refresh,
    }),
    [admin, loading, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
