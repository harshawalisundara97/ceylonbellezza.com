import { readJwtClaims } from "./jwt";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const RENEW_BELOW_MS = 15 * 60_000;

/** What each console keeps its token in. */
export interface TokenStore {
  getToken: () => string | null;
  saveToken: (token: string) => void;
}

export interface SignInResult {
  access_token: string;
  must_change_password: boolean;
  must_set_up_two_step: boolean;
}

/**
 * Returns a function to call before each request. It swaps a token that is
 * about to run out for a new one, so people aren't signed out while working.
 */
export function tokenRenewer({ getToken, saveToken }: TokenStore): () => Promise<void> {
  let running: Promise<void> | null = null;

  async function renew(token: string) {
    try {
      const response = await fetch(`${API_URL}/auth/refresh`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) return; // the request itself will say what is wrong
      const { access_token }: SignInResult = await response.json();
      // Signing out or changing the password meanwhile must win.
      if (getToken() === token) saveToken(access_token);
    } catch {
      // Offline: the current token may still work.
    }
  }

  return async () => {
    const token = getToken();
    const expires = readJwtClaims(token)?.exp;
    if (!token || typeof expires !== "number") return;
    const left = expires * 1000 - Date.now();
    if (left <= 0 || left > RENEW_BELOW_MS) return;
    running ??= renew(token).finally(() => {
      running = null;
    });
    await running;
  };
}
