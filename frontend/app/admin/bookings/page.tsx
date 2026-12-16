"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { CalendarDays, ChevronLeft, ChevronRight, List, CalendarX2, Check, CheckCheck } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import {
  AdminService,
  Availability,
  DashboardBooking,
  StaffMember,
  addDays,
  fetchBookings,
  formatDate,
  formatTime,
  isSameDay,
  sortByTime,
  startOfDay,
  toIsoDate,
} from "@/lib/adminData";
import { PageHeader } from "@/components/ui/PageHeading";
import Button from "@/components/ui/Button";
import SegmentedControl from "@/components/ui/SegmentedControl";
import SearchInput from "@/components/ui/SearchInput";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Avatar from "@/components/ui/Avatar";
import StatusBadge from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";
import DayCalendar from "./DayCalendar";
import BookingDetailModal, { updateBookingStatus } from "./BookingDetailModal";

type View = "day" | "list";
type StatusFilter = "all" | DashboardBooking["status"];

const LIST_DAYS = 7;

function matchesSearch(b: DashboardBooking, q: string) {
  if (!q) return true;
  const hay = `${b.customer_name} ${b.customer_phone} ${b.customer_email} ${b.service_name} ${b.staff_name ?? ""}`.toLowerCase();
  return hay.includes(q.toLowerCase());
}

export default function BookingsPage() {
  const [view, setView] = useState<View>("day");
  const [selectedDate, setSelectedDate] = useState(() => startOfDay(new Date()));
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [query, setQuery] = useState("");
  const [bookings, setBookings] = useState<DashboardBooking[]>([]);
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [services, setServices] = useState<AdminService[]>([]);
  const [availability, setAvailability] = useState<Map<string, Availability[]>>(new Map());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<DashboardBooking | null>(null);
  const [quickUpdating, setQuickUpdating] = useState<string | null>(null);
  const { showToast } = useToast();

  // Reference data (staff, services, working hours) loads once.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [staffData, serviceData] = await Promise.all([
          adminFetch<StaffMember[]>("/dashboard/staff"),
          adminFetch<AdminService[]>("/dashboard/services"),
        ]);
        if (cancelled) return;
        setStaff(staffData);
        setServices(serviceData);
        const hours = await Promise.all(
          staffData.map((s) => adminFetch<Availability[]>(`/dashboard/staff/${s.id}/availability`).catch(() => [] as Availability[]))
        );
        if (!cancelled) setAvailability(new Map(staffData.map((s, i) => [s.id, hours[i]])));
      } catch {
        // Bookings load reports the error state.
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const rangeEnd = view === "day" ? selectedDate : addDays(selectedDate, LIST_DAYS - 1);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      // The API filters by UTC day; pad by a day either side and filter by local day here.
      const data = await fetchBookings(addDays(selectedDate, -1), addDays(rangeEnd, 1));
      const start = selectedDate.getTime();
      const end = addDays(rangeEnd, 1).getTime();
      setBookings(data.filter((b) => {
        const t = new Date(b.scheduled_at).getTime();
        return t >= start && t < end;
      }));
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Couldn't load bookings. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedDate, view]);

  useEffect(() => {
    load();
  }, [load]);

  const serviceById = useMemo(() => new Map(services.map((s) => [s.id, s])), [services]);
  const durationByService = useMemo(() => new Map(services.map((s) => [s.id, s.duration_minutes])), [services]);

  const searched = useMemo(() => bookings.filter((b) => matchesSearch(b, query)), [bookings, query]);
  const counts = useMemo(() => {
    const c = { all: searched.length, pending: 0, confirmed: 0, completed: 0, cancelled: 0 };
    for (const b of searched) c[b.status] += 1;
    return c;
  }, [searched]);
  const visible = useMemo(
    () => sortByTime(searched.filter((b) => statusFilter === "all" || b.status === statusFilter)),
    [searched, statusFilter]
  );

  function applyUpdate(updated: DashboardBooking) {
    setBookings((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
  }

  async function quickUpdate(booking: DashboardBooking, status: DashboardBooking["status"]) {
    setQuickUpdating(booking.id);
    try {
      applyUpdate(await updateBookingStatus(booking, status));
      showToast(status === "confirmed" ? "Booking confirmed" : "Booking marked as completed", "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't update the booking. Try again.", "error");
    } finally {
      setQuickUpdating(null);
    }
  }

  const step = view === "day" ? 1 : LIST_DAYS;
  const isToday = isSameDay(selectedDate, new Date());
  const rangeLabel =
    view === "day"
      ? formatDate(selectedDate, { weekday: "long", day: "numeric", month: "long", year: "numeric" })
      : `${formatDate(selectedDate, { day: "numeric", month: "short" })} – ${formatDate(rangeEnd, { day: "numeric", month: "short", year: "numeric" })}`;

  const groupedByDay = useMemo(() => {
    const groups = new Map<string, DashboardBooking[]>();
    for (const b of visible) {
      const key = toIsoDate(new Date(b.scheduled_at));
      groups.set(key, [...(groups.get(key) ?? []), b]);
    }
    return Array.from(groups.entries());
  }, [visible]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Appointments"
        title="Bookings"
        description="See who's in the chair, confirm new requests and keep the day on track."
        actions={
          <SegmentedControl<View>
            label="Bookings view"
            value={view}
            onChange={setView}
            options={[
              { value: "day", label: "Day", icon: CalendarDays },
              { value: "list", label: "Week list", icon: List },
            ]}
          />
        }
      />

      {/* Toolbar */}
      <h2 className="-mb-2 font-serif text-2xl font-semibold text-ink" aria-live="polite">{rangeLabel}</h2>
      <div className="flex flex-col gap-3 rounded-lg border border-line/80 bg-card p-3 shadow-xs xl:flex-row xl:items-center">
        <div className="flex items-center gap-2">
          <div className="flex items-center">
            <Button variant="secondary" size="icon" onClick={() => setSelectedDate((d) => addDays(d, -step))} aria-label={view === "day" ? "Previous day" : "Previous week"} className="rounded-r-none">
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <Button variant="secondary" size="icon" onClick={() => setSelectedDate((d) => addDays(d, step))} aria-label={view === "day" ? "Next day" : "Next week"} className="-ml-px rounded-l-none">
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
          <Button variant={isToday ? "ghost" : "secondary"} size="md" onClick={() => setSelectedDate(startOfDay(new Date()))} disabled={isToday}>
            Today
          </Button>
          <label className="relative">
            <span className="sr-only">Jump to date</span>
            <input
              type="date"
              value={toIsoDate(selectedDate)}
              onChange={(e) => {
                if (!e.target.value) return;
                const [y, m, d] = e.target.value.split("-").map(Number);
                setSelectedDate(new Date(y, m - 1, d));
              }}
              className="h-10 rounded-sm border border-line bg-card px-2.5 font-mono text-[13px] text-ink focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/10"
            />
          </label>
        </div>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center xl:ml-auto">
          <SegmentedControl<StatusFilter>
            label="Filter by status"
            size="sm"
            value={statusFilter}
            onChange={setStatusFilter}
            options={[
              { value: "all", label: "All", count: counts.all },
              { value: "pending", label: "Pending", count: counts.pending },
              { value: "confirmed", label: "Confirmed", count: counts.confirmed },
              { value: "completed", label: "Completed", count: counts.completed },
              { value: "cancelled", label: "Cancelled", count: counts.cancelled },
            ]}
          />
          <SearchInput label="Search bookings" placeholder="Client, phone, service…" value={query} onChange={setQuery} className="sm:w-60" />
        </div>
      </div>

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : loading ? (
        <div className="space-y-3">
          <Skeleton className="h-[68px] rounded-lg" />
          <Skeleton className="h-[420px] rounded-lg" />
        </div>
      ) : view === "day" ? (
        staff.length === 0 && bookings.length === 0 ? (
          <EmptyState
            icon={CalendarX2}
            title="Add your team to start scheduling"
            description="Each team member gets a column in the day view. Add people on the Team page."
          />
        ) : visible.length === 0 && (query || statusFilter !== "all") ? (
          <EmptyState icon={CalendarX2} title="No bookings match" description="Clear the search or choose another status to see more of the day." compact />
        ) : (
          <>
            {visible.length === 0 && (
              <p className="rounded-md border border-dashed border-line bg-card/60 px-4 py-3 text-sm text-taupe">
                No bookings on this day yet. New online bookings will appear here automatically.
              </p>
            )}
            <DayCalendar
              date={selectedDate}
              bookings={visible}
              staff={staff}
              durationByService={durationByService}
              availability={availability}
              onSelectBooking={setSelected}
            />
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-taupe">
              {(["pending", "confirmed", "completed", "cancelled"] as const).map((s) => (
                <span key={s} className="inline-flex items-center gap-1.5">
                  <span
                    className={cn(
                      "h-2.5 w-2.5 rounded-[3px] border-l-[3px]",
                      s === "pending" && "border-warning bg-warning-light",
                      s === "confirmed" && "border-info bg-info-light",
                      s === "completed" && "border-success bg-success-light",
                      s === "cancelled" && "border-danger/60 bg-card ring-1 ring-line"
                    )}
                  />
                  {s.charAt(0).toUpperCase() + s.slice(1)}
                </span>
              ))}
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2.5 w-4 rounded-[3px]" style={{ backgroundImage: "repeating-linear-gradient(135deg, rgb(var(--color-surface)) 0 3px, rgb(var(--color-hairline)) 3px 6px)" }} />
                Outside working hours
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span className="h-px w-4 bg-danger" /> Now
              </span>
            </div>
          </>
        )
      ) : visible.length === 0 ? (
        <EmptyState
          icon={CalendarX2}
          title={query || statusFilter !== "all" ? "No bookings match" : "A quiet week"}
          description={query || statusFilter !== "all" ? "Clear the search or choose another status." : "There are no bookings in these seven days yet."}
        />
      ) : (
        <div className="space-y-6">
          {groupedByDay.map(([day, items]) => (
            <section key={day}>
              <h2 className="mb-2 flex items-baseline gap-3 px-1">
                <span className="font-serif text-xl font-semibold text-ink">
                  {formatDate(new Date(`${day}T00:00:00`), { weekday: "long", day: "numeric", month: "long" })}
                </span>
                <span className="text-xs text-taupe">
                  {items.length} {items.length === 1 ? "booking" : "bookings"}
                </span>
              </h2>
              <ul className="divide-y divide-hairline overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
                {items.map((b) => {
                  const svc = serviceById.get(b.service_id);
                  return (
                    <li key={b.id} className="group flex flex-col gap-3 px-4 py-3.5 transition-colors hover:bg-surface/50 sm:flex-row sm:items-center">
                      <button type="button" onClick={() => setSelected(b)} className="flex min-w-0 flex-1 items-center gap-4 text-left">
                        <span className="w-14 shrink-0 font-mono text-sm text-ink">{formatTime(b.scheduled_at)}</span>
                        <Avatar name={b.customer_name} size="sm" />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-semibold text-ink group-hover:text-accent">{b.customer_name}</span>
                          <span className="block truncate text-[13px] text-taupe">
                            {b.service_name}
                            {svc ? ` · ${svc.duration_minutes} min` : ""} · {b.staff_name ?? "Any stylist"}
                          </span>
                        </span>
                      </button>
                      <div className="flex items-center gap-2 pl-[72px] sm:pl-0">
                        <StatusBadge status={b.status} />
                        {b.status === "pending" && (
                          <Button size="sm" variant="secondary" loading={quickUpdating === b.id} onClick={() => quickUpdate(b, "confirmed")}>
                            <Check className="h-3.5 w-3.5" aria-hidden /> Confirm
                          </Button>
                        )}
                        {b.status === "confirmed" && new Date(b.scheduled_at) <= new Date() && (
                          <Button size="sm" variant="secondary" loading={quickUpdating === b.id} onClick={() => quickUpdate(b, "completed")}>
                            <CheckCheck className="h-3.5 w-3.5" aria-hidden /> Complete
                          </Button>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}
        </div>
      )}

      <BookingDetailModal
        booking={selected}
        durationMinutes={selected ? serviceById.get(selected.service_id)?.duration_minutes : undefined}
        price={selected ? serviceById.get(selected.service_id)?.price : undefined}
        onClose={() => setSelected(null)}
        onStatusChanged={applyUpdate}
      />
    </div>
  );
}
