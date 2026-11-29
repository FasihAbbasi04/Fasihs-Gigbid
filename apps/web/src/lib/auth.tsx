import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";
import { api, getToken, setToken, unwrap } from "./api/client";

export interface Me {
  user: { username: string; display_name: string };
  settings: Record<string, unknown> & { onboarded?: boolean };
}

interface AuthState {
  me: Me | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, password: string, displayName?: string) => Promise<void>;
  logout: () => void;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    if (!getToken()) {
      setMe(null);
      setLoading(false);
      return;
    }
    try {
      setMe((await unwrap(api.GET("/auth/me"))) as unknown as Me);
    } catch {
      setMe(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    const onOut = () => setMe(null);
    window.addEventListener("gigbid:signed-out", onOut);
    return () => window.removeEventListener("gigbid:signed-out", onOut);
  }, [refresh]);

  const login = async (username: string, password: string) => {
    const res = await unwrap(api.POST("/auth/login", { body: { username, password } }));
    setToken(res.token);
    await refresh();
  };
  const register = async (username: string, password: string, display_name?: string) => {
    const res = await unwrap(api.POST("/auth/register", { body: { username, password, display_name } }));
    setToken(res.token);
    await refresh();
  };
  const logout = () => {
    setToken(null);
    setMe(null);
  };

  return (
    <AuthContext.Provider value={{ me, loading, login, register, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}
