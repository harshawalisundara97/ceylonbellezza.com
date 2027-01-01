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
  /** Null for older bookings until the client list is opened. */
  client_record_id: string | null;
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

/** The latest bookings of one team member, newest first. */
export const fetchStaffBookings = (staffId: string) => {
  const today = startOfDay(new Date());
  const params = new URLSearchParams({
    from_date: toIsoDate(addDays(today, -365)), to_date: toIsoDate(addDays(today, 90)), staff_id: staffId, newest_first: "true", limit: "30",
  });
  return adminFetch<DashboardBooking[]>(`/dashboard/bookings?${params}`);
};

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

export type SetupStepName = "profile" | "services" | "hours" | "team";

export interface SalonSetup {
  online_booking: boolean;
  /** Clients can book at least one service. */
  ready: boolean;
  steps: { name: SetupStepName; done: boolean; optional: boolean; services: string[] }[];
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

export interface Availability {
  id: string;
  staff_id: string;
  day_of_week: number; // 0 = Monday
  start_time: string;
  end_time: string;
}
