import { clearToken, getToken } from "./auth";
import type { EvidenceUploadResult } from "./types";

export const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function extractErrorMessage(bodyText: string, fallback: string): string {
  try {
    const parsed = JSON.parse(bodyText) as { detail?: unknown };
    if (typeof parsed.detail === "string") return parsed.detail;
    if (Array.isArray(parsed.detail)) {
      return parsed.detail
        .map((item) =>
          typeof item === "object" && item !== null && "msg" in item
            ? String((item as { msg: unknown }).msg)
            : JSON.stringify(item)
        )
        .join("; ");
    }
  } catch {
    // Non-JSON error body
  }
  return bodyText || fallback;
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (
    init.body !== undefined &&
    !(init.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });

  if (response.status === 401) {
    clearToken();
    if (typeof window !== "undefined" && window.location.pathname !== "/login") {
      window.location.assign("/login");
    }
  }

  if (!response.ok) {
    const text = await response.text();
    throw new ApiError(
      response.status,
      extractErrorMessage(text, `Request failed with status ${response.status}`)
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export function uploadEvidenceWithProgress(
  caseId: string,
  file: File,
  options: { sourceLabel?: string; kind?: string },
  onProgress: (percent: number) => void
): Promise<EvidenceUploadResult> {
  return new Promise((resolve, reject) => {
    const token = getToken();
    const formData = new FormData();
    formData.append("file", file);
    if (options.sourceLabel?.trim()) {
      formData.append("source_label", options.sourceLabel.trim());
    }
    if (options.kind?.trim()) {
      formData.append("kind", options.kind.trim());
    }

    const xhr = new XMLHttpRequest();
    xhr.open("POST", `${API_BASE}/api/v1/cases/${caseId}/evidence`);
    if (token) {
      xhr.setRequestHeader("Authorization", `Bearer ${token}`);
    }

    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable && event.total > 0) {
        const pct = Math.min(100, Math.round((event.loaded / event.total) * 100));
        onProgress(pct);
      }
    };

    xhr.onload = () => {
      if (xhr.status === 401) {
        clearToken();
        if (typeof window !== "undefined") {
          window.location.assign("/login");
        }
        reject(new ApiError(401, "Session expired"));
        return;
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as EvidenceUploadResult);
        } catch {
          reject(new ApiError(xhr.status, "Invalid JSON response from server"));
        }
        return;
      }
      reject(
        new ApiError(
          xhr.status,
          extractErrorMessage(xhr.responseText, `Upload failed (${xhr.status})`)
        )
      );
    };

    xhr.onerror = () => {
      reject(new ApiError(0, "Network error during upload"));
    };

    xhr.send(formData);
  });
}
