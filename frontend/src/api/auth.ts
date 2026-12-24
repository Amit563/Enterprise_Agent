import { csrfToken, fetchJson } from "./client";

export interface AuthenticatedUser {
  id: string;
  username: string;
  role_code: string;
  permissions: string[];
}

export interface AuthResponse {
  access_token: string;
  token_type: "bearer";
  user: AuthenticatedUser;
}

function json(body: unknown): RequestInit {
  return {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

function csrfHeaders(): HeadersInit {
  const token = csrfToken();
  return token ? { "X-CSRF-Token": token } : {};
}

export function login(username: string, password: string): Promise<AuthResponse> {
  return fetchJson<AuthResponse>("/api/v1/auth/login", json({ username, password }));
}

export function refresh(): Promise<AuthResponse> {
  return fetchJson<AuthResponse>("/api/v1/auth/refresh", {
    method: "POST",
    headers: csrfHeaders(),
  });
}

export function logout(accessToken: string): Promise<{ status: "logged_out" }> {
  return fetchJson<{ status: "logged_out" }>("/api/v1/auth/logout", {
    method: "POST",
    headers: { Authorization: `Bearer ${accessToken}`, ...csrfHeaders() },
  });
}
