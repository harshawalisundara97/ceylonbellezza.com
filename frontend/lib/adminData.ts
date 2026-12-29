import { adminFetch } from "./adminApi";
import { addDays, startOfDay, toIsoDate } from "./salonTime";
import { FreeTimes } from "./types";

export type BookingStatus = "pending" | "confirmed" | "completed" | "no_show" | "cancelled";

export interface DashboardBooking {
  id: string;
  salon_id: string;
  service_id: string;
  staff_id: string | null;
  customer_name: string;
  customer_phone: string;
  customer_email: string;
  gender: string;
  scheduled_at: string;
  ends_at: string;
  /** Length and price as booked, not as the service is now. */
  duration_minutes: number;
  price: number;
  reference: string;
  status: BookingStatus;
  service_name: string;
  staff_name: string | null;
}

export interface StaffMember {
  id: string;
  name: string;
  photo_url: string | null;
  bio: string;
  service_ids: string[];
  /** No longer working here. Kept for past bookings. */
  archived: boolean;
}

export interface AdminService {
  id: string;
  name: string;
  description: string;
  category: string;
  price: number;
  duration_minutes: number;
  /** No longer offered. Kept for past bookings. */
  archived: boolean;
}

export const BOOKING_STATUSES: BookingStatus[] = ["pending", "confirmed", "completed", "no_show", "cancelled"];

export function fetchBookings(from: Date, to: Date, status?: string): Promise<DashboardBooking[]> {
  const params = new URLSearchParams({ from_date: toIsoDate(from), to_date: toIsoDate(to) });
  if (status) params.set("status", status);
  return adminFetch<DashboardBooking[]>(`/dashboard/bookings?${params.toString()}`);
}

/** Bookings over a wide window, used for dashboards, client and staff history. */
export function fetchBookingHistory(daysBack = 365, daysForward = 120): Promise<DashboardBooking[]> {
  const today = startOfDay(new Date());
  return fetchBookings(addDays(today, -daysBack), addDays(today, daysForward));
}

export interface TimeOff {
  id: string;
  /** Null for the whole salon. */
  staff_id: string | null;
  first_day: string;
  /** Null when it goes on until removed. */
  last_day: string | null;
  /** Both null for whole days. */
  start_time: string | null;
  end_time: string | null;
  note: string;
}

export type SalonRole = "owner" | "manager" | "stylist";

export interface SignIn {
  id: string;
  email: string;
  role: SalonRole;
  /** Whose bookings a stylist sees. */
  staff_id: string | null;
  must_change_password: boolean;
}

export interface SalonProfile {
  slug: string;
  status: string;
  name: string;
  address: string;
  city: string;
  phone: string;
  cover_image: string;
  /** Of the person signed in. */
  your_role: SalonRole;
  /** Set for stylists. */
  your_staff_id: string | null;
}

export interface SavedBooking extends DashboardBooking {
  email_sent: boolean;
}

export interface NewSalonBooking {
  service_id: string;
  staff_id: string | null;
  scheduled_at: string;
  customer_name: string;
  customer_phone: string;
  customer_email: string;
  gender: string;
}

/** Free times as the salon sees them. Give the booking when moving it, so it isn't in its own way. */
export function fetchSalonFreeTimes(
  choice: { serviceId: string; staffId: string; bookingId?: string }, from: string, days: number
): Promise<FreeTimes> {
  const params = new URLSearchParams({ service_id: choice.serviceId, from_date: from, days: String(days) });
  if (choice.staffId) params.set("staff_id", choice.staffId);
  if (choice.bookingId) params.set("booking_id", choice.bookingId);
  return adminFetch<FreeTimes>(`/dashboard/bookings/availability?${params}`);
}

export const createSalonBooking = (booking: NewSalonBooking) =>
  adminFetch<SavedBooking>("/dashboard/bookings", { method: "POST", body: JSON.stringify(booking) });

export const moveSalonBooking = (id: string, scheduledAt: string, staffId: string) =>
  adminFetch<SavedBooking>(`/dashboard/bookings/${id}/move`, {
    method: "POST",
    body: JSON.stringify({ scheduled_at: scheduledAt, staff_id: staffId || null }),
  });

export function sortByTime(bookings: DashboardBooking[], direction: "asc" | "desc" = "asc"): DashboardBooking[] {
  const factor = direction === "asc" ? 1 : -1;
  return [...bookings].sort((a, b) => factor * (new Date(a.scheduled_at).getTime() - new Date(b.scheduled_at).getTime()));
}

export interface ClientSummary {
  key: string;
  name: string;
  email: string;
  phone: string;
  bookings: DashboardBooking[];
  visits: number;
  upcoming: number;
  cancelled: number;
  lastVisit: string | null;
  nextVisit: string | null;
  firstSeen: string;
  spend: number;
}

/**
 * Group bookings into clients. The platform has no customer accounts, so a
 * client is identified by email (falling back to phone).
 */
export function deriveClients(bookings: DashboardBooking[]): ClientSummary[] {
  const now = Date.now();
  const groups = new Map<string, DashboardBooking[]>();
  for (const booking of bookings) {
    const key = (booking.customer_email || booking.customer_phone).trim().toLowerCase();
    const list = groups.get(key) ?? [];
    list.push(booking);
    groups.set(key, list);
  }
  const clients: ClientSummary[] = [];
  for (const [key, list] of Array.from(groups.entries())) {
    const sorted = sortByTime(list);
    const latest = sorted[sorted.length - 1];
    const past = sorted.filter((b) => b.status === "completed");
    const future = sorted.filter((b) => new Date(b.scheduled_at).getTime() >= now && (b.status === "pending" || b.status === "confirmed"));
    clients.push({
      key,
      name: latest.customer_name,
      email: latest.customer_email,
      phone: latest.customer_phone,
      bookings: sorted,
      visits: past.length,
      upcoming: future.length,
      cancelled: sorted.filter((b) => b.status === "cancelled").length,
      lastVisit: past.length ? past[past.length - 1].scheduled_at : null,
      nextVisit: future.length ? future[0].scheduled_at : null,
      firstSeen: sorted[0].scheduled_at,
      spend: past.reduce((sum, b) => sum + b.price, 0),
    });
  }
  return clients.sort((a, b) => a.name.localeCompare(b.name));
}

export interface Availability {
  id: string;
  staff_id: string;
  day_of_week: number; // 0 = Monday
  start_time: string;
  end_time: string;
}

export function clientKey(booking: Pick<DashboardBooking, "customer_email" | "customer_phone">): string {
  return (booking.customer_email || booking.customer_phone).trim().toLowerCase();
}
