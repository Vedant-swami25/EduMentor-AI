"use client";

/* ============================================
   EduMentorAI — Auth Context Provider
   ============================================ */

import {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
  type ReactNode,
} from "react";
import { useRouter } from "next/navigation";
import type { LoginRequest, RegisterRequest, User } from "@/lib/types";
import * as authApi from "@/lib/api/auth";
import { clearTokens, getStoredToken } from "@/lib/api/client";

interface AuthContextValue {
  user: User | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (data: LoginRequest) => Promise<void>;
  register: (data: RegisterRequest) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  useEffect(() => {
    let active = true;
    async function init() {
      const token = getStoredToken();
      if (!token) {
        if (active) setIsLoading(false);
        return;
      }
      try {
        const profile = await authApi.getProfile();
        if (active) setUser(profile);
      } catch {
        clearTokens();
        if (active) setUser(null);
      } finally {
        if (active) setIsLoading(false);
      }
    }
    init();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (data: LoginRequest) => {
    await authApi.login(data);
    const profile = await authApi.getProfile();
    setUser(profile);
  }, []);

  const register = useCallback(async (data: RegisterRequest) => {
    await authApi.register(data);
    const profile = await authApi.getProfile();
    setUser(profile);
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } finally {
      setUser(null);
      clearTokens();
      router.push("/login");
    }
  }, [router]);

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: !!user,
        isLoading,
        login,
        register,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
