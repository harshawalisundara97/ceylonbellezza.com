import { adminFetch } from "./adminApi";
import { addDays, startOfDay, toIsoDate } from "./salonTime";
import { FreeTimes, ServiceOption } from "./types";

export type BookingStatus = "pending" | "confirmed" | "completed" | "no_show" | "cancelled";

/** One service of a visit, as agreed when it was booked. */
export interface BookedService {
  id: string;
  service_id: string;
  service_name: string;
  staff_id: string | null;
  staff_name: string | null;
  starts_at: string;
  ends_at: string;
  duration_minutes: number;
  price: number;
}

export interface DashboardBooking {
  id: string;
  salon_id: string;
  /** Of the first service. */
  service_id: string;
  staff_id: string | null;
  customer_name: string;
  customer_phone: string;
  customer_email: string;
  gender: string;
  scheduled_at: string;
  ends_at: string;
  /** Of the whole visit. Length and price as booked, not as the service is now. */
  duration_minutes: number;
  price: number;
  reference: string;
  status: BookingStatus;
  /** Of every service. */
  service_name: string;
  /** Everyone who does something. */
  staff_name: string | null;
  /** In order, straight after each other. */
  services: BookedService[];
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
  /** With options, the lowest price and the shortest length among them. */
  price: number;
  duration_minutes: number;
  /** Empty, or at least two. */
  options: ServiceOption[];
  /** No longer offered. Kept for past bookings. */
  archived: boolean;
}

/** Something that can be booked or sold: a service, or one option of it. */
export interface MenuItem {
  key: string;
  service: AdminService;
  option_id: string | null;
  name: string;
  price: number;
  duration_minutes: number;
}

export const menuKey = (serviceId: string, optionId?: string | null) => (optionId ? `${serviceId}:${optionId}` : serviceId);

/** What a salon offers now. A service with options is there once for each of them. */
export const menuItems = (services: AdminService[]): MenuItem[] =>
  services.filter((service) => !service.archived).flatMap<MenuItem>((service) =>
    service.options.length === 0
      ? [{ key: service.id, service, option_id: null, name: service.name, price: service.price, duration_minutes: service.duration_minutes }]
      : service.options.map(({ id, name, price, duration_minutes }) => ({
          key: menuKey(service.id, id), service, option_id: id, name: `${service.name} (${name})`, price, duration_minutes,
        }))
  );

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
  /** A visit that had started was changed, and now a stylist has two at once. */
  overlaps: boolean;
}

/** A service someone picks for a visit. With an id, one the visit already has. */
export interface VisitChoice {
  key: number;
  id?: string;
  service_id: string;
  /** Of a new service that has options. */
  option_id?: string | null;
  /** Empty for anyone who is free. */
  staff_id: string;
}

const chosen = (choices: VisitChoice[]) => choices.map(({ id, service_id, option_id, staff_id }) => ({ id, service_id, option_id, staff_id: staff_id || null }));

export interface NewSalonBooking {
  scheduled_at: string;
  customer_name: string;
  customer_phone: string;
  customer_email: string;
  gender: string;
}

/** Free times as the salon sees them, for all these services. Give the booking when changing it, so it isn't in its own way. */
export const fetchSalonFreeTimes = (choices: VisitChoice[], from: string, days: number, bookingId?: string) =>
  adminFetch<FreeTimes>("/dashboard/bookings/availability", {
    method: "POST",
    body: JSON.stringify({ services: chosen(choices), booking_id: bookingId, from_date: from, days }),
  });

export function createSalonBooking(booking: NewSalonBooking, choices: VisitChoice[]) {
  const [first, ...more] = chosen(choices);
  return adminFetch<SavedBooking>("/dashboard/bookings", { method: "POST", body: JSON.stringify({ ...booking, ...first, more_services: more }) });
}

export const changeSalonBooking = (id: string, scheduledAt: string, choices: VisitChoice[]) =>
  adminFetch<SavedBooking>(`/dashboard/bookings/${id}/move`, {
    method: "POST",
    body: JSON.stringify({ scheduled_at: scheduledAt, services: chosen(choices) }),
  });

/** What one stylist does of a visit without a break, for calendars. */
export interface CalendarBlock {
  key: string;
  booking: DashboardBooking;
  staff_id: string | null;
  service_name: string;
  starts_at: string;
  ends_at: string;
  duration_minutes: number;
}

export function calendarBlocks(booking: DashboardBooking): CalendarBlock[] {
  const blocks: CalendarBlock[] = [];
  for (const { id, staff_id, service_name, starts_at, ends_at, duration_minutes } of booking.services) {
    const last = blocks[blocks.length - 1];
    if (last && last.staff_id === staff_id) {
      last.service_name += `, ${service_name}`;
      last.ends_at = ends_at;
      last.duration_minutes += duration_minutes;
    } else {
      blocks.push({ key: id, booking, staff_id, service_name, starts_at, ends_at, duration_minutes });
    }
  }
  return blocks;
}

/** One row for each stylist, and one for what names nobody. A stylist only gets their own row, so colleagues' parts are left out. */
export function byStylist(bookings: DashboardBooking[], staff: StaffMember[]) {
  const blocks = bookings.flatMap(calendarBlocks);
  const rows = staff
    .map((member) => ({ id: member.id, name: member.name, photo: member.photo_url, archived: member.archived, blocks: blocks.filter((b) => b.staff_id === member.id) }))
    .filter((row) => !row.archived || row.blocks.length > 0);
  const nobody = blocks.filter((b) => !b.staff_id || staff.length === 0); // without the team, they are better shown here than not at all
  return nobody.length > 0 ? [...rows, { id: "unassigned", name: "Any stylist", photo: null, archived: false, blocks: nobody }] : rows;
}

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
