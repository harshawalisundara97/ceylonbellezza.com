import { adminFetch } from "./adminApi";
import type { DashboardBooking } from "./adminData";
import { jsonFile, saveFile } from "./saveFile";

export type ClientSort = "recent" | "visits" | "name";

export interface ClientItem {
  id: string;
  name: string;
  phone: string;
  email: string;
  visits: number;
  last_visit: string | null;
  next_visit: string | null;
}

export interface ClientDetail extends ClientItem {
  notes: string;
  /** Null before the first booking, for clients who came from a spreadsheet. */
  first_seen: string | null;
  upcoming: number;
  cancelled: number;
  no_shows: number;
  completed_value: number;
  /** Records with the same phone number. */
  possible_duplicates: Pick<ClientItem, "id" | "name" | "phone" | "email">[];
}

export const fetchClients = (q: string, sort: ClientSort, skip: number, limit = 50) =>
  adminFetch<{ clients: ClientItem[]; total: number }>(`/dashboard/clients?${new URLSearchParams({ q, sort, skip: String(skip), limit: String(limit) })}`);

export const fetchClient = (id: string) => adminFetch<ClientDetail>(`/dashboard/clients/${encodeURIComponent(id)}`);

export const fetchClientBookings = (id: string, skip: number) =>
  adminFetch<{ bookings: DashboardBooking[]; total: number }>(`/dashboard/clients/${encodeURIComponent(id)}/bookings?skip=${skip}`);

export const saveClientNotes = (id: string, notes: string) =>
  adminFetch<ClientDetail>(`/dashboard/clients/${id}/notes`, { method: "PUT", body: JSON.stringify({ notes }) });

export const mergeClients = (keep: string, other: string) =>
  adminFetch<ClientDetail>(`/dashboard/clients/${keep}/merge`, { method: "POST", body: JSON.stringify({ other_id: other }) });

export const downloadClient = async (id: string) => saveFile(jsonFile(await adminFetch<unknown>(`/dashboard/clients/${id}/export`)), "client-data.json");

export const eraseClient = (id: string) => adminFetch<void>(`/dashboard/clients/${id}`, { method: "DELETE" });
