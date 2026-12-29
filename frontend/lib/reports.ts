import { adminFetch, adminFile } from "./adminApi";
import type { BookingStatus, DashboardBooking } from "./adminData";
import { lastDays, Period, periodQuery } from "@/components/admin/PeriodPicker";

export interface ReportRow {
  id: string | null;
  name: string;
  /** Everything but cancelled bookings. */
  booked: number;
  completed: number;
  no_shows: number;
  value: number;
}

export interface Report {
  statuses: Record<BookingStatus, number>;
  value: number;
  taken: number;
  refunded: number;
  clients: number;
  new_clients: number;
  services: ReportRow[];
  staff: ReportRow[];
  days: { day: string; booked: number; value: number }[];
}

export interface Overview {
  has_bookings: boolean;
  today: DashboardBooking[];
  coming: number;
  coming_pending: number;
  pending: DashboardBooking[];
  pending_count: number;
  statuses_30: Record<BookingStatus, number>;
  value_30: number;
  clients_30: number;
  days: { day: string; booked: number }[];
  services_90: ReportRow[];
  team: { staff_id: string; week: number; completed_30: number }[];
}

export const fetchReport = (days: Period) => adminFetch<Report>(`/dashboard/reports?${periodQuery(days)}`);
export const fetchOverview = () => adminFetch<Overview>("/dashboard/overview");

/** How often each service was booked in the last 90 days. */
export const fetchServiceCounts = () => fetchReport(lastDays(90)).then((report) => new Map(report.services.map((s) => [s.id ?? "", s.booked])));

export async function downloadBookings(days: Period): Promise<void> {
  const url = URL.createObjectURL(await adminFile(`/dashboard/reports/bookings.csv?${periodQuery(days)}`));
  const link = document.createElement("a");
  link.href = url;
  link.download = `bookings-${days.from}-to-${days.to}.csv`;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
