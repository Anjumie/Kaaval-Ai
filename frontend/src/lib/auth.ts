import type { UserRole } from "./types";

const TOKEN_STORAGE_KEY = "kaaval_access_token";

export interface JwtClaims {
  sub: string;
  role: UserRole;
  exp: number;
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setToken(token: string): void {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
}

export function clearToken(): void {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(TOKEN_STORAGE_KEY);
}

export function decodeJwtClaims(token: string): JwtClaims | null {
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const base64 = parts[1].replace(/-/g, "+").replace(/_/g, "/");
    const padded = base64.padEnd(base64.length + ((4 - (base64.length % 4)) % 4), "=");
    const json = atob(padded);
    const parsed = JSON.parse(json) as Partial<JwtClaims>;
    if (!parsed.sub || !parsed.role || typeof parsed.exp !== "number") {
      return null;
    }
    return parsed as JwtClaims;
  } catch {
    return null;
  }
}

export function isTokenValid(token: string | null): boolean {
  if (!token) return false;
  const claims = decodeJwtClaims(token);
  if (!claims) return false;
  return claims.exp * 1000 > Date.now();
}

export function getSessionClaims(): JwtClaims | null {
  const token = getToken();
  if (!isTokenValid(token)) return null;
  return decodeJwtClaims(token!);
}
