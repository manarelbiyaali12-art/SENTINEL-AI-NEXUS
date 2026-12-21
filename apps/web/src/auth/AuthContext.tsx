import { useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { api, setCsrf, type SessionUser } from "../services/api";
import type { Role } from "../types";

interface Auth {
  user: SessionUser | null;
  loading: boolean;
  login: (username: string, password: string, totp?: string) => Promise<void>;
  demo: (role: Role) => Promise<void>;
  logout: () => Promise<void>;
  can: (permission: string) => boolean;
}
const Context = createContext<Auth | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<SessionUser | null>(null);
  const [loading, setLoading] = useState(true);
  const queryClient = useQueryClient();

  const apply = useCallback((session: { user: SessionUser; csrf: string } | null) => {
    setCsrf(session?.csrf ?? "");
    setUser(session?.user ?? null);
    queryClient.clear(); // aucune donnée d'un autre compte ne reste en cache
  }, [queryClient]);

  useEffect(() => {
    api.me().then((s) => { setCsrf(s.csrf); setUser(s.user); }).catch(() => setUser(null)).finally(() => setLoading(false));
    const expired = () => { setCsrf(""); setUser(null); };
    window.addEventListener("sentinel:unauthorized", expired);
    return () => window.removeEventListener("sentinel:unauthorized", expired);
  }, []);

  const value = useMemo<Auth>(() => ({
    user, loading,
    login: async (username, password, totp) => apply(await api.login(username, password, totp)),
    demo: async (role) => apply(await api.demoLogin(role)),
    logout: async () => { try { await api.logout(); } finally { apply(null); } },
    can: (permission) => !!user?.permissions.includes(permission),
  }), [user, loading, apply]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useAuth(): Auth {
  const ctx = useContext(Context);
  if (!ctx) throw new Error("AuthProvider manquant");
  return ctx;
}

/** Garde de route : sans session valide, retour à l'écran de connexion. La vraie protection reste côté serveur. */
export function RequireAuth({ children, permission }: { children: ReactNode; permission?: string }) {
  const { user, loading, can } = useAuth();
  const location = useLocation();
  if (loading) return <div className="grid min-h-screen place-items-center muted" role="status">…</div>;
  if (!user) return <Navigate to="/login" state={{ from: location.pathname + location.search }} replace />;
  if (permission && !can(permission)) return <Navigate to="/command" replace />;
  return <>{children}</>;
}
