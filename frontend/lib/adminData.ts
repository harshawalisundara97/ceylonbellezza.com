import { adminFetch } from "./adminApi";
import { addDays, startOfDay, toIsoDate } from "./salonTime";

export type BookingStatus = "pending" | "confirmed" | "completed" | "cancelled";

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
}

export interface AdminService {
  id: string;
  name: string;
  description: string;
  category: string;
  price: number;
  duration_minutes: number;
}

export const BOOKING_STATUSES: BookingStatus[] = ["pending", "confirmed", "completed", "cancelled"];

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
