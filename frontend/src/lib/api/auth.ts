/* ============================================
   EduMentorAI — Auth API
   ============================================ */

import {
  apiClient,
  clearTokens,
  getStoredRefreshToken,
  storeTokens,
} from "./client";
import type {
  AuthTokens,
  ForgotPasswordResponse,
  LoginRequest,
  RegisterRequest,
  User,
} from "@/lib/types";

export async function register(data: RegisterRequest): Promise<AuthTokens> {
  const tokens = await apiClient.post<AuthTokens>("/api/v1/auth/register", data, {
    noAuth: true,
  });
  storeTokens(tokens.access_token, tokens.refresh_token);
  return tokens;
}

export async function login(data: LoginRequest): Promise<AuthTokens> {
  const tokens = await apiClient.post<AuthTokens>("/api/v1/auth/login", data, {
    noAuth: true,
  });
  storeTokens(tokens.access_token, tokens.refresh_token);
  return tokens;
}

export async function logout(): Promise<void> {
  const refreshToken = getStoredRefreshToken();
  try {
    await apiClient.post(
      "/api/v1/auth/logout",
      { refresh_token: refreshToken },
      { noAuth: true, retries: 0 }
    );
  } catch {
    // Always clear local session even if backend is unreachable
  } finally {
    clearTokens();
  }
}

export async function getProfile(): Promise<User> {
  return apiClient.get<User>("/api/v1/auth/profile");
}

export async function forgotPassword(data: {
  email: string;
}): Promise<ForgotPasswordResponse> {
  return apiClient.post<ForgotPasswordResponse>(
    "/api/v1/auth/forgot-password",
    data,
    { noAuth: true }
  );
}

export async function resetPassword(data: {
  token: string;
  password: string;
  confirm_password: string;
}): Promise<{ success: boolean; message: string }> {
  return apiClient.post<{ success: boolean; message: string }>(
    "/api/v1/auth/reset-password",
    data,
    { noAuth: true }
  );
}

export async function changePassword(data: {
  current_password: string;
  new_password: string;
  confirm_password: string;
}): Promise<{ success: boolean; message: string }> {
  return apiClient.post<{ success: boolean; message: string }>(
    "/api/v1/auth/change-password",
    data
  );
}

export async function exportAccountData(): Promise<Record<string, unknown>> {
  return apiClient.get<Record<string, unknown>>("/api/v1/auth/export");
}

export async function deleteAccount(password: string): Promise<{ success: boolean; message: string }> {
  return apiClient.delete<{ success: boolean; message: string }>("/api/v1/auth/account", {
    password,
  });
}
