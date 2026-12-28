import { apiErrorMessage } from "./apiError";
import { getToken, clearToken, saveToken } from "./platformAuth";
import { SignInResult, tokenRenewer } from "./session";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const renewToken = tokenRenewer({ getToken, saveToken });

export class PlatformApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export async function platformFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  await renewToken();
  const token = getToken();
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${API_URL}${path}`, { ...options, headers });

  if (response.status === 401) {
    clearToken();
    if (typeof window !== "undefined") {
      window.location.href = "/platform/login";
    }
    throw new PlatformApiError(401, "Not authenticated");
  }

  // A temporary password has to be replaced before anything else.
  if (response.status === 428 && window.location.pathname !== "/platform/account") {
    window.location.href = "/platform/account";
  }

  if (!response.ok) {
    throw new PlatformApiError(response.status, await apiErrorMessage(response, "Request failed"));
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

export async function loginPlatformAdmin(email: string, password: string): Promise<SignInResult> {
  const response = await fetch(`${API_URL}/auth/platform-admin/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!response.ok) {
    throw new PlatformApiError(response.status, await apiErrorMessage(response, "We couldn't sign you in. Please try again."));
  }
  return response.json();
}
