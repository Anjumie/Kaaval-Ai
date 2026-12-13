import { API_BASE, ApiError } from "./api";
import { clearToken, getToken } from "./auth";
import type { TokenResponse, UserProfile } from "./types";

export interface LoginStepPayload {
  identifier: string;
  identifierKind: "email" | "officer_id";
  password: string;
}

export interface LoginStepResult {
  status: "authenticated" | "mfa_required";
  accessToken?: string;
  mfaChallengeToken?: string;
}

export interface MfaVerifyPayload {
  challengeToken?: string;
  identifier: string;
  otp: string;
}

export const GENERIC_AUTH_ERROR =
  "Unable to sign in. Check your credentials or contact your administrator.";
export const MFA_REQUIRED_ERROR = "Additional verification is required.";
export const INACTIVE_ACCOUNT_ERROR =
  "Your account is inactive. Contact your administrator.";

function mapGenericAuthFailure(status: number, rawDetail: string): string {
  const lowered = rawDetail.toLowerCase();
  if (lowered.includes("inactive")) {
    return INACTIVE_ACCOUNT_ERROR;
  }
  if (lowered.includes("mfa") || lowered.includes("otp") || status === 428) {
    return MFA_REQUIRED_ERROR;
  }
  return GENERIC_AUTH_ERROR;
}

/**
 * Proposed FastAPI contract: POST /api/v1/auth/login
 * Sends officer identifier + password; never logs or persists the password.
 */
export async function loginWithCredentials(
  payload: LoginStepPayload
): Promise<LoginStepResult> {
  const body =
    payload.identifierKind === "email"
      ? { identifier: payload.identifier, email: payload.identifier, password: payload.password }
      : { identifier: payload.identifier, officer_id: payload.identifier, password: payload.password };

  const response = await fetch(`${API_BASE}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    const text = await response.text();
    throw new ApiError(response.status, mapGenericAuthFailure(response.status, text));
  }

  const data = (await response.json()) as Partial<TokenResponse> & {
    mfa_required?: boolean;
    challenge_token?: string;
  };

  if (data.mfa_required && data.challenge_token) {
    return {
      status: "mfa_required",
      mfaChallengeToken: data.challenge_token,
    };
  }

  if (data.access_token) {
    return {
      status: "authenticated",
      accessToken: data.access_token,
    };
  }

  throw new ApiError(500, GENERIC_AUTH_ERROR);
}

/**
 * Proposed FastAPI contract: POST /api/v1/auth/mfa/verify
 * Verifies the 6-digit authenticator OTP on the backend (never client-side).
 */
export async function verifyMfaOtp(
  payload: MfaVerifyPayload,
  bearerCandidate?: string
): Promise<TokenResponse> {
  const headers = new Headers({ "Content-Type": "application/json" });
  if (bearerCandidate) {
    headers.set("Authorization", `Bearer ${bearerCandidate}`);
  }

  const response = await fetch(`${API_BASE}/api/v1/auth/mfa/verify`, {
    method: "POST",
    headers,
    body: JSON.stringify({
      challenge_token: payload.challengeToken,
      identifier: payload.identifier,
      otp: payload.otp,
    }),
  });

  if (!response.ok) {
    const text = await response.text();
    if (response.status === 404 || response.status === 405) {
      throw new ApiError(
        response.status,
        "MFA verification endpoint (POST /api/v1/auth/mfa/verify) is not yet enabled on this server. Client-side OTP bypass is disabled."
      );
    }
    throw new ApiError(response.status, mapGenericAuthFailure(response.status, text));
  }

  return (await response.json()) as TokenResponse;
}

/**
 * Proposed FastAPI contract: POST /api/v1/auth/logout
 */
export async function logoutSession(): Promise<void> {
  const token = getToken();
  try {
    if (token) {
      await fetch(`${API_BASE}/api/v1/auth/logout`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
    }
  } catch {
    // Ignore network/404 errors when backend logout endpoint is not yet implemented
  } finally {
    clearToken();
  }
}

/**
 * Contract: GET /api/v1/auth/me
 */
export async function fetchCurrentOfficer(): Promise<UserProfile> {
  const token = getToken();
  const response = await fetch(`${API_BASE}/api/v1/auth/me`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) {
    throw new ApiError(response.status, GENERIC_AUTH_ERROR);
  }
  return (await response.json()) as UserProfile;
}
