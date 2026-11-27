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
  // Synchronously initialize token and user from localStorage to eliminate logout on refresh
  const [token, setToken] = useState<string | null>(() => {
    if (typeof window !== "undefined") {
      return localStorage.getItem("sm_token");
    }
    return null;
  });

  const [user, setUser] = useState<UserResponse | null>(() => {
    if (typeof window !== "undefined") {
      const saved = localStorage.getItem("sm_user");
      if (saved) {
        try {
          return JSON.parse(saved);
        } catch {
          return null;
        }
      }
    }
    return null;
  });

  const [loading, setLoading] = useState<boolean>(() => {
    if (typeof window !== "undefined") {
      const t = localStorage.getItem("sm_token");
      const u = localStorage.getItem("sm_user");
      if (t && !u) return true;
      return false;
    }
    return true;
  });

  useEffect(() => {
    const storedToken = localStorage.getItem("sm_token");
    if (!storedToken) {
      setLoading(false);
      return;
    }

    // Verify token with backend
    authApi
      .me()
      .then((r) => {
        setUser(r.data);
        localStorage.setItem("sm_user", JSON.stringify(r.data));
      })
      .catch((err) => {
        // ONLY log out if the backend explicitly rejected credentials with 401
        if (err?.response?.status === 401) {
          localStorage.removeItem("sm_token");
          localStorage.removeItem("sm_user");
          setToken(null);
          setUser(null);
        }
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  const login = async (username: string, password: string) => {
    const r = await authApi.login(username, password);
    const accessToken = r.data.access_token;
    localStorage.setItem("sm_token", accessToken);
    setToken(accessToken);

    if (r.data.user) {
      setUser(r.data.user);
      localStorage.setItem("sm_user", JSON.stringify(r.data.user));
    } else {
      try {
        const me = await authApi.me();
        setUser(me.data);
        localStorage.setItem("sm_user", JSON.stringify(me.data));
      } catch {
        const fallbackUser: UserResponse = { id: 1, username, email: "" };
        setUser(fallbackUser);
        localStorage.setItem("sm_user", JSON.stringify(fallbackUser));
      }
    }
  };

  const register = async (username: string, password: string, email?: string) => {
    await authApi.register(username, password, email);
    await login(username, password);
  };

  const logout = () => {
    localStorage.removeItem("sm_token");
    localStorage.removeItem("sm_user");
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
