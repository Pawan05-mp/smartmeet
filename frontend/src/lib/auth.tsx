"use client";
import React, { createContext, useContext, useEffect, useState, ReactNode } from "react";
import { authApi, UserResponse } from "@/lib/api";

interface AuthCtx {
  user: UserResponse | null;
  token: string | null;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, password: string, email?: string) => Promise<void>;
  logout: () => void;
  loading: boolean;
}

const AuthContext = createContext<AuthCtx | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserResponse | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const stored = typeof window !== "undefined" ? localStorage.getItem("sm_token") : null;
    if (stored) {
      setToken(stored);
      authApi.me().then(r => setUser(r.data)).catch(() => {
        localStorage.removeItem("sm_token");
        setToken(null);
      }).finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, []);

  const login = async (username: string, password: string) => {
    const r = await authApi.login(username, password);
    localStorage.setItem("sm_token", r.data.access_token);
    setToken(r.data.access_token);
    const me = await authApi.me();
    setUser(me.data);
  };

  const register = async (username: string, password: string, email?: string) => {
    await authApi.register(username, password, email);
    await login(username, password);
  };

  const logout = () => {
    localStorage.removeItem("sm_token");
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, login, register, logout, loading }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be inside AuthProvider");
  return ctx;
}
