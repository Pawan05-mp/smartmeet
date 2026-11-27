"use client";
import React, { createContext, useContext, ReactNode } from "react";
import { UserResponse } from "@/lib/api";

interface AuthCtx {
  user: UserResponse;
  token: string;
  login: (username: string, password: string) => Promise<void>;
  register: (username: string, password: string, email?: string) => Promise<void>;
  logout: () => void;
  loading: boolean;
}

const DEFAULT_USER: UserResponse = {
  id: 1,
  username: "Workspace",
  email: "workspace@smartmeet.local",
};

const AuthContext = createContext<AuthCtx>({
  user: DEFAULT_USER,
  token: "workspace-token",
  login: async () => {},
  register: async () => {},
  logout: () => {},
  loading: false,
});

export function AuthProvider({ children }: { children: ReactNode }) {
  return (
    <AuthContext.Provider
      value={{
        user: DEFAULT_USER,
        token: "workspace-token",
        login: async () => {},
        register: async () => {},
        logout: () => {},
        loading: false,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
