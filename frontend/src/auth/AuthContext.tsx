import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, apiError, tokenStore, userStore } from "../api/client";
import type { Me, Role } from "../types";

interface AuthContextValue {
  user: Me | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  setSession: (token: string, nextUser: Me) => void;
  hasRole: (...roles: Role[]) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<Me | null>(() => userStore.get());
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = tokenStore.get();
    if (!token) {
      setLoading(false);
      return;
    }
    api
      .get("/auth/me")
      .then(({ data }) => {
        setUser(data);
        userStore.set(data);
      })
      .catch(() => tokenStore.clear())
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    const { data } = await api.post<{ access_token: string; user: Me }>("/auth/login", {
      email,
      password,
    });
    tokenStore.set(data.access_token);
    userStore.set(data.user);
    setUser(data.user);
  };

  const setSession = (token: string, nextUser: Me) => {
    tokenStore.set(token);
    userStore.set(nextUser);
    setUser(nextUser);
  };

  const logout = () => {
    tokenStore.clear();
    setUser(null);
    window.location.href = "/login";
  };

  const hasRole = (...roles: Role[]) => (user ? roles.includes(user.role) : false);

  const value = useMemo(
    () => ({ user, loading, login, logout, setSession, hasRole }),
    [user, loading],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider");
  return context;
}

export function errorMessage(error: unknown): string {
  return apiError(error);
}