import { msg } from "./i18n/core";
import { apiErrorMessage } from "./apiError";
import { BookingCreatePayload, ChosenService, ClientBooking, CreatedBooking, FreeTimes, LeadCreatePayload, Review, SalonDetail, SalonSearch } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export interface SalonQuery {
  q?: string;
  city?: string;
  category?: string;
  min_price?: string;
  max_price?: string;
  /** YYYY-MM-DD */
  free_on?: string;
  latitude?: number;
  longitude?: number;
  sort?: string;
  page?: number;
  per_page?: number;
}

export async function searchSalons(query: SalonQuery): Promise<SalonSearch> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) if (value !== undefined && value !== "") params.set(key, String(value));
  const response = await fetch(`${API_URL}/search?${params}`, { cache: "no-store" });
  if (!response.ok) {
    throw new Error(await apiErrorMessage(response, msg("We couldn't load salons right now. Check your connection and try again.")));
  }
  return response.json();
}

export async function getSalonBySlug(slug: string): Promise<SalonDetail | null> {
  const response = await fetch(`${API_URL}/salons/${slug}`, { cache: "no-store" });
  if (response.status === 404) {
    return null;
  }
  if (!response.ok) {
    throw new Error(`Failed to fetch salon ${slug}: ${response.status}`);
  }
  return response.json();
}

export async function getReviews(slug: string, skip = 0): Promise<{ reviews: Review[]; total: number }> {
  const response = await fetch(`${API_URL}/salons/${slug}/reviews?skip=${skip}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Failed to fetch reviews: ${response.status}`);
  return response.json();
}

/** The address part of every listed salon, for the sitemap. */
export async function getSalonSlugs(): Promise<string[]> {
  const response = await fetch(`${API_URL}/salons`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Failed to fetch salons: ${response.status}`);
  return ((await response.json()) as { slug: string }[]).map((salon) => salon.slug);
}

/** A refused booking or change. `taken` means the time has gone and the free times need reloading. */
export class BookingError extends Error {
  constructor(message: string, readonly taken: boolean, readonly notFound = false) {
    super(message);
  }
}

/** When all of these services fit after each other. */
export async function getFreeTimes(slug: string, services: ChosenService[], from: string, days: number): Promise<FreeTimes> {
  const response = await fetch(`${API_URL}/salons/${slug}/availability`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ services, from_date: from, days }),
  });
  if (!response.ok) {
    throw new Error(`Failed to fetch free times: ${response.status}`);
  }
  return response.json();
}

export async function createBooking(slug: string, { services, ...payload }: BookingCreatePayload): Promise<CreatedBooking> {
  const [first, ...more] = services;
  const response = await fetch(`${API_URL}/salons/${slug}/bookings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...payload, ...first, more_services: more }),
  });
  if (!response.ok) {
    throw new BookingError(
      await apiErrorMessage(response, msg("We couldn't send your booking. Please try again.")),
      response.status === 409
    );
  }
  return response.json();
}

/** Calls for the private booking link. Its code goes in a header, so it never appears in an address. */
async function clientBookingFetch<T>(token: string, path: string, body?: unknown): Promise<T> {
  const response = await fetch(`${API_URL}/booking${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json", "X-Booking-Token": token },
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
  });
  if (!response.ok) {
    throw new BookingError(
      await apiErrorMessage(response, msg("Something went wrong. Please try again.")),
      response.status === 409,
      response.status === 404
    );
  }
  return response.json();
}

export const getClientBooking = (token: string) => clientBookingFetch<ClientBooking>(token, "");

export const cancelClientBooking = (token: string) => clientBookingFetch<ClientBooking>(token, "/cancel", {});

export const moveClientBooking = (token: string, scheduledAt: string) =>
  clientBookingFetch<ClientBooking>(token, "/reschedule", { scheduled_at: scheduledAt });

export const reviewClientBooking = (token: string, rating: number, comment: string) =>
  clientBookingFetch<ClientBooking>(token, "/review", { rating, comment });

export const getClientFreeTimes = (token: string, from: string, days: number) =>
  clientBookingFetch<FreeTimes>(token, `/availability?${new URLSearchParams({ from_date: from, days: String(days) })}`);

export async function createLead(payload: LeadCreatePayload): Promise<void> {
  const response = await fetch(`${API_URL}/leads`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await apiErrorMessage(response, msg("We couldn't send your details. Please try again.")));
  }
}
