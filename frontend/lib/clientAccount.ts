import { msg } from "./i18n/core";
import { apiErrorMessage } from "./apiError";
import { jsonFile, saveFile } from "./saveFile";
import type { SalonSummary } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "cb_client_token";

export interface HistoryItem {
  reference: string;
  status: string;
  salon_name: string;
  service_name: string;
  scheduled_at: string;
  price: number;
  /** Opens the booking at /booking#… */
  token: string;
}

export class ClientApiError extends Error {
  constructor(message: string, readonly signedOut: boolean) {
    super(message);
  }
}

export const isSignedIn = () => localStorage.getItem(TOKEN_KEY) !== null;
export const forgetClient = () => localStorage.removeItem(TOKEN_KEY);

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const token = localStorage.getItem(TOKEN_KEY);
  let response: Response;
  try {
    response = await fetch(`${API_URL}/client${path}`, {
      method,
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
    });
  } catch {
    throw new ClientApiError(msg("Couldn't reach the server. Check your connection and try again."), false);
  }
  if (response.status === 401 && localStorage.getItem(TOKEN_KEY) === token) forgetClient();
  if (!response.ok) throw new ClientApiError(await apiErrorMessage(response, msg("Something went wrong. Please try again.")), response.status === 401);
  return response.status === 204 ? (undefined as T) : response.json();
}

export const askForSignInLink = (email: string) => call<{ detail: string }>("/sign-in-link", "POST", { email });

export async function signInWithLink(token: string): Promise<void> {
  const { access_token } = await call<{ access_token: string }>("/sign-in", "POST", { token });
  localStorage.setItem(TOKEN_KEY, access_token);
}

export const signOutEverywhere = () => call<void>("/end-sessions", "POST").then(forgetClient);
export const getMe = () => call<{ email: string }>("/me");
export const getHistory = (skip = 0) => call<{ bookings: HistoryItem[]; total: number }>(`/bookings?skip=${skip}`);
export const getFavourites = () => call<SalonSummary[]>("/favourites");
export const setFavourite = (slug: string, on: boolean) => call<void>(`/favourites/${slug}`, on ? "PUT" : "DELETE");
export const downloadMyData = async () => saveFile(jsonFile(await call<unknown>("/export")), "my-ceylon-bellezza-data.json");
export const deleteMyData = () => call<void>("/me", "DELETE").then(forgetClient);
