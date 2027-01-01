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

/** With two-step sign-in on, the password only gives a `code_token` to send with the code. */
export type OperatorSignIn = (SignInResult & { code_token: null }) | { code_token: string };

async function signIn<T>(step: string, body: unknown): Promise<T> {
  const response = await fetch(`${API_URL}/auth/platform-admin/${step}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw new PlatformApiError(response.status, await apiErrorMessage(response, "We couldn't sign you in. Please try again."));
  }
  return response.json();
}

export const loginPlatformAdmin = (email: string, password: string) => signIn<OperatorSignIn>("login", { email, password });

export const sendOperatorCode = (codeToken: string, code: string) => signIn<SignInResult>("code", { code_token: codeToken, code });
