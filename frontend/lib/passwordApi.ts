import { msg } from "./i18n/core";
import { apiErrorMessage } from "./apiError";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type AccountKind = "salon" | "platform";

export const LOGIN_PATH: Record<AccountKind, string> = { salon: "/admin/login", platform: "/platform/login" };

async function post<T>(path: string, body: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/auth/${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error(msg("Couldn't reach the server. Check your connection and try again."));
  }
  if (!response.ok) throw new Error(await apiErrorMessage(response, msg("Something went wrong. Please try again.")));
  return response.json();
}

export const askForResetLink = (account: AccountKind, email: string) =>
  post<{ detail: string }>("forgot-password", { account, email });

export const resetPassword = (token: string, newPassword: string) =>
  post<{ account: AccountKind }>("reset-password", { token, new_password: newPassword });
