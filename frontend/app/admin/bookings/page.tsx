"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CalendarDays, CalendarRange, ChevronLeft, ChevronRight, List, CalendarX2, Check, CheckCheck, Plus } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { Availability, DashboardBooking, StaffMember, fetchBookings, sortByTime } from "@/lib/adminData";
import { addDays, formatDate, formatTime, isSameDay, startOfDay, toIsoDate, fromIsoDate, weekday } from "@/lib/salonTime";
import { PageHeader } from "@/components/ui/PageHeading";
import { useNewBookings } from "@/components/admin/NewBookings";
import Button from "@/components/ui/Button";
import SegmentedControl from "@/components/ui/SegmentedControl";
import SearchInput from "@/components/ui/SearchInput";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Avatar from "@/components/ui/Avatar";
import StatusBadge, { statusMeta } from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";
import { useAdminSalon } from "@/components/admin/AdminSalonContext";
import DayCalendar from "./DayCalendar";
import WeekCalendar from "./WeekCalendar";
import NewBookingModal from "./NewBookingModal";
import BookingDetailModal, { updateBookingStatus } from "./BookingDetailModal";

type View = "day" | "week" | "list";
type StatusFilter = "all" | DashboardBooking["status"];

const LIST_DAYS = 7;

function matchesSearch(b: DashboardBooking, q: string) {
  if (!q) return true;
  const hay = `${b.customer_name} ${b.customer_phone} ${b.customer_email} ${b.reference} ${b.service_name} ${b.staff_name ?? ""}`.toLowerCase();
  return hay.includes(q.toLowerCase());
}

export default function BookingsPage() {
  const [view, setView] = useState<View>("day");
  const [selectedDate, setSelectedDate] = useState(() => startOfDay(new Date()));
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [query, setQuery] = useState("");
  const [bookings, setBookings] = useState<DashboardBooking[]>([]);
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [availability, setAvailability] = useState<Map<string, Availability[]>>(new Map());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<DashboardBooking | null>(null);
  const [adding, setAdding] = useState(false);
  const [quickUpdating, setQuickUpdating] = useState<string | null>(null);
  const { showToast } = useToast();
  const { salon } = useAdminSalon();

  // Reference data (staff, working hours) loads once.
  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const staffData = await adminFetch<StaffMember[]>("/dashboard/staff");
        if (cancelled) return;
        setStaff(staffData);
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

  // The week calendar runs from Monday; the list starts on the chosen day.
  const rangeStart = view === "week" ? addDays(selectedDate, -weekday(selectedDate)) : selectedDate;
  const rangeEnd = view === "day" ? selectedDate : addDays(rangeStart, LIST_DAYS - 1);

  const load = useCallback(async (quietly = false) => {
    if (!quietly) {
      setLoading(true);
      setError(null);
    }
    try {
      setBookings(await fetchBookings(rangeStart, rangeEnd));
    } catch (err) {
      // What is on screen is better than an error nobody asked for.
      if (!quietly) setError(err instanceof AdminApiError ? err.message : "Couldn't load bookings. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedDate, view]);

  useEffect(() => {
    load();
  }, [load]);

  const { arrivals, recount } = useNewBookings();
  const shownArrivals = useRef(arrivals);
  useEffect(() => {
    if (shownArrivals.current === arrivals) return;
    shownArrivals.current = arrivals;
    load(true);
  }, [arrivals, load]);

  const searched = useMemo(() => bookings.filter((b) => matchesSearch(b, query)), [bookings, query]);
  const counts = useMemo(() => {
    const c = { all: searched.length, pending: 0, confirmed: 0, completed: 0, no_show: 0, cancelled: 0 };
    for (const b of searched) c[b.status] += 1;
    return c;
  }, [searched]);
  const visible = useMemo(
    () => sortByTime(searched.filter((b) => statusFilter === "all" || b.status === statusFilter)),
    [searched, statusFilter]
  );

  function applyUpdate(updated: DashboardBooking) {
    setBookings((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
    recount();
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

  // Stylists only get their own bookings, so a column for each colleague would look falsely empty.
  const shownStaff = salon?.your_role === "stylist" ? staff.filter((s) => s.id === salon.your_staff_id) : staff;
  const step = view === "day" ? 1 : LIST_DAYS;
  const isToday = isSameDay(selectedDate, new Date());
  const rangeLabel =
    view === "day"
      ? formatDate(selectedDate, { weekday: "long", day: "numeric", month: "long", year: "numeric" })
      : `${formatDate(rangeStart, { day: "numeric", month: "short" })} – ${formatDate(rangeEnd, { day: "numeric", month: "short", year: "numeric" })}`;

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
          <>
          {salon && salon.your_role !== "stylist" && (
            <Button onClick={() => setAdding(true)}><Plus className="h-4 w-4" aria-hidden /> New booking</Button>
          )}
          <SegmentedControl<View>
            label="Bookings view"
            value={view}
            onChange={setView}
            options={[
              { value: "day", label: "Day", icon: CalendarDays },
              { value: "week", label: "Week", icon: CalendarRange },
              { value: "list", label: "Week list", icon: List },
            ]}
          />
          </>
        }
      />

      {/* Toolbar */}
      <h2 className="-mb-2 font-serif text-2xl font-semibold text-ink" aria-live="polite">{rangeLabel}</h2>
      <div className="flex flex-col gap-3 rounded-lg border border-line/80 bg-card p-3 shadow-xs 2xl:flex-row 2xl:items-center">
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
                setSelectedDate(fromIsoDate(e.target.value));
              }}
              className="h-10 rounded-sm border border-line bg-card px-2.5 font-mono text-[13px] text-ink focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/10"
            />
          </label>
        </div>
        <div className="flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-center 2xl:ml-auto">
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
              { value: "no_show", label: "No-show", count: counts.no_show },
              { value: "cancelled", label: "Cancelled", count: counts.cancelled },
            ]}
          />
          <SearchInput label="Search bookings" placeholder="Client, phone, service…" value={query} onChange={setQuery} className="sm:w-60" />
        </div>
      </div>

      {error ? (
        <ErrorState message={error} onRetry={() => load()} />
      ) : loading ? (
        <div className="space-y-3">
          <Skeleton className="h-[68px] rounded-lg" />
          <Skeleton className="h-[420px] rounded-lg" />
        </div>
      ) : view === "week" ? (
        <WeekCalendar
          monday={rangeStart}
          bookings={visible}
          staff={shownStaff}
          onSelectBooking={setSelected}
          onSelectDay={(day) => {
            setSelectedDate(day);
            setView("day");
          }}
        />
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
              staff={shownStaff}
              availability={availability}
              onSelectBooking={setSelected}
            />
            <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-taupe">
              {(["pending", "confirmed", "completed", "no_show", "cancelled"] as const).map((s) => (
                <span key={s} className="inline-flex items-center gap-1.5">
                  <span
                    className={cn(
                      "h-2.5 w-2.5 rounded-[3px] border-l-[3px]",
                      s === "pending" && "border-warning bg-warning-light",
                      s === "confirmed" && "border-info bg-info-light",
                      s === "completed" && "border-success bg-success-light",
                      s === "no_show" && "border-taupe bg-surface",
                      s === "cancelled" && "border-danger/60 bg-card ring-1 ring-line"
                    )}
                  />
                  {statusMeta(s).label}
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
                  {formatDate(fromIsoDate(day), { weekday: "long", day: "numeric", month: "long" })}
                </span>
                <span className="text-xs text-taupe">
                  {items.length} {items.length === 1 ? "booking" : "bookings"}
                </span>
              </h2>
              <ul className="divide-y divide-hairline overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
                {items.map((b) => {
                  return (
                    <li key={b.id} className="group flex flex-col gap-3 px-4 py-3.5 transition-colors hover:bg-surface/50 sm:flex-row sm:items-center">
                      <button type="button" onClick={() => setSelected(b)} className="flex min-w-0 flex-1 items-center gap-4 text-left">
                        <span className="w-14 shrink-0 font-mono text-sm text-ink">{formatTime(b.scheduled_at)}</span>
                        <Avatar name={b.customer_name} size="sm" />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-semibold text-ink group-hover:text-accent">{b.customer_name}</span>
                          <span className="block truncate text-[13px] text-taupe">
                            {b.service_name}
                            {` · ${b.duration_minutes} min`} · {b.staff_name ?? "Any stylist"}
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
        onClose={() => setSelected(null)}
        onChanged={applyUpdate}
      />
      {adding && (
        <NewBookingModal
          staff={staff}
          onClose={() => setAdding(false)}
          onCreated={(booking) => {
            setAdding(false);
            const day = startOfDay(new Date(booking.scheduled_at));
            if (isSameDay(day, selectedDate)) load();
            else setSelectedDate(day);
          }}
        />
      )}
    </div>
  );
}
