import { apiErrorMessage } from "./apiError";
import { getToken, clearToken, saveToken } from "./adminAuth";
import { SignInResult, tokenRenewer } from "./session";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const renewToken = tokenRenewer({ getToken, saveToken });

export class AdminApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

async function send(path: string, options: RequestInit): Promise<Response> {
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
      window.location.href = "/admin/login";
    }
    throw new AdminApiError(401, "Not authenticated");
  }

  // A temporary password has to be replaced before anything else.
  if (response.status === 428 && window.location.pathname !== "/admin/account") {
    window.location.href = "/admin/account";
  }

  if (!response.ok) {
    throw new AdminApiError(response.status, await apiErrorMessage(response, "Request failed"));
  }

  return response;
}

export async function adminFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await send(path, options);
  return response.status === 204 ? (undefined as T) : response.json();
}

/**
 * For what the console asks by itself. It never renews the sign-in, or a console left open would stay
 * signed in, and never leaves the page, where someone may be filling in a form. Null if it failed.
 */
export async function quietAdminFetch<T>(path: string): Promise<T | null> {
  const token = getToken();
  if (!token) return null;
  try {
    const response = await fetch(`${API_URL}${path}`, { headers: { Authorization: `Bearer ${token}` } });
    return response.ok ? await response.json() : null;
  } catch {
    return null;
  }
}

export const adminFile = (path: string): Promise<Blob> => send(path, {}).then((response) => response.blob());

export async function loginSalonAdmin(email: string, password: string): Promise<SignInResult> {
  const response = await fetch(`${API_URL}/auth/salon-admin/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!response.ok) {
    throw new AdminApiError(response.status, await apiErrorMessage(response, "We couldn't sign you in. Please try again."));
  }
  return response.json();
}
