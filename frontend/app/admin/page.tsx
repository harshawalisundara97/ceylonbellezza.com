"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowRight,
  CalendarCheck2,
  CalendarClock,
  CalendarDays,
  Check,
  Clock3,
  Contact,
  Hourglass,
  Images,
  Scissors,
  UsersRound,
  Wallet,
  FileText,
} from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import {
  AdminService,
  DashboardBooking,
  StaffMember,
  addDays,
  fetchBookingHistory,
  formatTime,
  isSameDay,
  sortByTime,
  startOfDay,
} from "@/lib/adminData";
import { formatCurrency } from "@/lib/format";
import { useAdminSalon } from "@/components/admin/AdminSalonContext";
import BookingsChart, { DayCount } from "@/components/admin/BookingsChart";
import BookingDetailModal, { updateBookingStatus } from "@/app/admin/bookings/BookingDetailModal";
import StatCard from "@/components/ui/StatCard";
import Card, { CardHeader } from "@/components/ui/Card";
import Avatar from "@/components/ui/Avatar";
import StatusBadge from "@/components/ui/StatusBadge";
import Button, { buttonClasses } from "@/components/ui/Button";
import Skeleton from "@/components/ui/Skeleton";
import ErrorState from "@/components/ui/ErrorState";
import EmptyState from "@/components/ui/EmptyState";
import { useToast } from "@/components/ui/Toast";

function greeting(d: Date) {
  const h = d.getHours();
  if (h < 12) return "Good morning";
  if (h < 17) return "Good afternoon";
  return "Good evening";
}

const PAST_DAYS = 14;
const FUTURE_DAYS = 7;

export default function AdminDashboardPage() {
  const { salon } = useAdminSalon();
  const [bookings, setBookings] = useState<DashboardBooking[]>([]);
  const [services, setServices] = useState<AdminService[]>([]);
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selected, setSelected] = useState<DashboardBooking | null>(null);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [now] = useState(() => new Date());
  const { showToast } = useToast();

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [b, s, st] = await Promise.all([
        fetchBookingHistory(90, 30),
        adminFetch<AdminService[]>("/dashboard/services"),
        adminFetch<StaffMember[]>("/dashboard/staff"),
      ]);
      setBookings(b);
      setServices(s);
      setStaff(st);
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Couldn't load your dashboard. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const serviceById = useMemo(() => new Map(services.map((s) => [s.id, s])), [services]);

  const stats = useMemo(() => {
    const today = startOfDay(now);
    const tomorrow = addDays(today, 1);
    const weekEnd = addDays(today, 8);
    const monthAgo = addDays(today, -30);
    const t = (b: DashboardBooking) => new Date(b.scheduled_at).getTime();
    const live = bookings.filter((b) => b.status !== "cancelled");

    const todays = sortByTime(live.filter((b) => t(b) >= today.getTime() && t(b) < tomorrow.getTime()));
    const nextUp = todays.find((b) => t(b) >= now.getTime() && b.status !== "completed");
    const upcomingWeek = live.filter((b) => t(b) >= tomorrow.getTime() && t(b) < weekEnd.getTime() && (b.status === "pending" || b.status === "confirmed"));
    const pending = sortByTime(bookings.filter((b) => b.status === "pending" && t(b) >= today.getTime()));
    const completed30 = bookings.filter((b) => b.status === "completed" && t(b) >= monthAgo.getTime() && t(b) < tomorrow.getTime());
    const value30 = completed30.reduce((sum, b) => sum + (serviceById.get(b.service_id)?.price ?? 0), 0);
    const recent30 = bookings.filter((b) => t(b) >= monthAgo.getTime() && t(b) < tomorrow.getTime());
    const statusMix = (["completed", "confirmed", "pending", "cancelled"] as const).map((s) => ({
      status: s,
      count: recent30.filter((b) => b.status === s).length,
    }));

    const days: DayCount[] = [];
    for (let i = -PAST_DAYS; i <= FUTURE_DAYS; i++) {
      const d = addDays(today, i);
      days.push({
        date: d,
        count: live.filter((b) => isSameDay(new Date(b.scheduled_at), d)).length,
        future: i > 0,
        today: i === 0,
      });
    }

    const ninetyAgo = addDays(today, -90).getTime();
    const serviceCounts = new Map<string, { name: string; count: number }>();
    for (const b of live) {
      if (t(b) < ninetyAgo) continue;
      const entry = serviceCounts.get(b.service_id) ?? { name: b.service_name, count: 0 };
      entry.count += 1;
      serviceCounts.set(b.service_id, entry);
    }
    const topServices = Array.from(serviceCounts.entries())
      .map(([id, v]) => ({ id, ...v }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 5);

    const teamLoad = staff
      .map((s) => ({
        staff: s,
        count: live.filter((b) => b.staff_id === s.id && t(b) >= today.getTime() && t(b) < weekEnd.getTime()).length,
      }))
      .sort((a, b) => b.count - a.count);

    const uniqueClients = new Set(recent30.map((b) => (b.customer_email || b.customer_phone).toLowerCase())).size;

    return { todays, nextUp, upcomingWeek, pending, completed30, value30, statusMix, recent30, days, topServices, teamLoad, uniqueClients };
  }, [bookings, now, serviceById, staff]);

  function applyUpdate(updated: DashboardBooking) {
    setBookings((prev) => prev.map((b) => (b.id === updated.id ? updated : b)));
  }

  async function confirm(b: DashboardBooking) {
    setConfirming(b.id);
    try {
      applyUpdate(await updateBookingStatus(b, "confirmed"));
      showToast("Booking confirmed", "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't confirm the booking. Try again.", "error");
    } finally {
      setConfirming(null);
    }
  }

  const dateLine = now.toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const isNewSalon = !loading && !error && bookings.length === 0;

  return (
    <div className="space-y-6">
      {/* Greeting */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-champagne">{dateLine}</p>
          <h1 className="mt-1.5 font-serif text-[2.25rem] font-semibold leading-tight text-ink sm:text-[2.6rem]">
            {greeting(now)}
            {salon ? <span className="italic text-accent">, {salon.name}</span> : null}
          </h1>
          <p className="mt-1 text-sm text-taupe">Here&rsquo;s how your salon is doing, from your live booking data.</p>
        </div>
        <Link href="/admin/bookings" className={buttonClasses("primary", "md")}>
          <CalendarDays className="h-4 w-4" aria-hidden /> Open today&rsquo;s calendar
        </Link>
      </div>

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : loading ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-[138px] rounded-lg" />
            ))}
          </div>
          <div className="grid gap-4 xl:grid-cols-3">
            <Skeleton className="h-80 rounded-lg xl:col-span-2" />
            <Skeleton className="h-80 rounded-lg" />
          </div>
        </>
      ) : (
        <>
          {/* KPI row */}
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard
              tone="forest"
              label="Appointments today"
              icon={CalendarCheck2}
              value={stats.todays.length}
              detail={
                stats.nextUp
                  ? `Next: ${formatTime(stats.nextUp.scheduled_at)} · ${stats.nextUp.customer_name}`
                  : stats.todays.length
                    ? "No more appointments today"
                    : "Nothing booked yet today"
              }
            />
            <StatCard
              label="Next 7 days"
              icon={CalendarClock}
              value={stats.upcomingWeek.length}
              detail={`${stats.upcomingWeek.filter((b) => b.status === "pending").length} still awaiting confirmation`}
            />
            <StatCard
              label="Completed · last 30 days"
              icon={Check}
              value={stats.completed30.length}
              detail={`${stats.uniqueClients} different ${stats.uniqueClients === 1 ? "client" : "clients"} booked`}
            />
            <StatCard
              label="Service value · last 30 days"
              icon={Wallet}
              value={<span className="text-[2rem]">{formatCurrency(stats.value30)}</span>}
              detail="Completed bookings at list price"
            />
          </div>

          {isNewSalon ? (
            <EmptyState
              icon={CalendarDays}
              title="Your first bookings will show up here"
              description="Once clients book through your public page, this dashboard fills with your schedule, trends and top services. Make sure your services and team are set up."
              action={
                <div className="flex flex-wrap justify-center gap-2">
                  <Link href="/admin/services" className={buttonClasses("primary", "sm")}>Add services</Link>
                  <Link href="/admin/staff" className={buttonClasses("secondary", "sm")}>Add your team</Link>
                </div>
              }
            />
          ) : (
            <>
              {/* Schedule + attention */}
              <div className="grid gap-4 xl:grid-cols-3">
                <Card className="xl:col-span-2" padding={false}>
                  <div className="p-5 pb-3">
                    <CardHeader
                      title="Today's schedule"
                      description={stats.todays.length ? `${stats.todays.length} appointments across your team` : undefined}
                      action={
                        <Link href="/admin/bookings" className="inline-flex items-center gap-1 text-[13px] font-medium text-accent hover:underline">
                          Calendar <ArrowRight className="h-3.5 w-3.5" aria-hidden />
                        </Link>
                      }
                    />
                  </div>
                  {stats.todays.length === 0 ? (
                    <div className="px-5 pb-5">
                      <EmptyState icon={Clock3} title="A clear day" description="No appointments are booked for today." compact />
                    </div>
                  ) : (
                    <ol className="relative max-h-[380px] overflow-y-auto px-5 pb-4 scrollbar-thin">
                      {stats.todays.map((b) => {
                        const svc = serviceById.get(b.service_id);
                        const past = new Date(b.scheduled_at).getTime() + (svc?.duration_minutes ?? 30) * 60_000 < now.getTime();
                        return (
                          <li key={b.id} className="relative flex gap-4 pb-1 last:pb-0">
                            <div className="flex w-12 shrink-0 flex-col items-end pt-3">
                              <span className={`font-mono text-[13px] ${past ? "text-taupe" : "text-ink"}`}>{formatTime(b.scheduled_at)}</span>
                            </div>
                            <div className="relative flex flex-col items-center pt-[18px]" aria-hidden>
                              <span className={`h-2 w-2 rounded-full ring-4 ring-card ${b === stats.nextUp ? "bg-champagne" : past ? "bg-line" : "bg-accent"}`} />
                              <span className="w-px flex-1 bg-hairline" />
                            </div>
                            <button
                              type="button"
                              onClick={() => setSelected(b)}
                              className={`mb-1 flex min-w-0 flex-1 items-center gap-3 rounded-md px-3 py-2.5 text-left transition-colors hover:bg-surface ${b === stats.nextUp ? "bg-champagne-light/40" : ""}`}
                            >
                              <span className="min-w-0 flex-1">
                                <span className="block truncate text-sm font-semibold text-ink">{b.customer_name}</span>
                                <span className="block truncate text-[13px] text-taupe">
                                  {b.service_name}
                                  {svc ? ` · ${svc.duration_minutes} min` : ""} · {b.staff_name ?? "Any stylist"}
                                </span>
                              </span>
                              <StatusBadge status={b.status} />
                            </button>
                          </li>
                        );
                      })}
                    </ol>
                  )}
                </Card>

                <Card padding={false}>
                  <div className="p-5 pb-3">
                    <CardHeader
                      title="Awaiting confirmation"
                      description={stats.pending.length ? `${stats.pending.length} upcoming ${stats.pending.length === 1 ? "request" : "requests"}` : undefined}
                    />
                  </div>
                  {stats.pending.length === 0 ? (
                    <div className="px-5 pb-5">
                      <EmptyState icon={Hourglass} title="All caught up" description="Every upcoming booking has been confirmed." compact />
                    </div>
                  ) : (
                    <ul className="max-h-[380px] divide-y divide-hairline overflow-y-auto border-t border-hairline scrollbar-thin">
                      {stats.pending.slice(0, 8).map((b) => (
                        <li key={b.id} className="flex items-center gap-3 px-5 py-3">
                          <button type="button" onClick={() => setSelected(b)} className="flex min-w-0 flex-1 items-center gap-3 text-left">
                            <Avatar name={b.customer_name} size="sm" />
                            <span className="min-w-0">
                              <span className="block truncate text-sm font-medium text-ink hover:text-accent">{b.customer_name}</span>
                              <span className="block truncate text-xs text-taupe">
                                {new Date(b.scheduled_at).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short" })} ·{" "}
                                <span className="font-mono">{formatTime(b.scheduled_at)}</span> · {b.service_name}
                              </span>
                            </span>
                          </button>
                          <Button size="sm" variant="secondary" loading={confirming === b.id} onClick={() => confirm(b)} aria-label={`Confirm ${b.customer_name}'s booking`}>
                            <Check className="h-3.5 w-3.5" aria-hidden /> Confirm
                          </Button>
                        </li>
                      ))}
                    </ul>
                  )}
                </Card>
              </div>

              {/* Trend + mix */}
              <div className="grid gap-4 xl:grid-cols-3">
                <Card className="xl:col-span-2">
                  <CardHeader title="Bookings per day" description={`Last ${PAST_DAYS} days and the week ahead · cancelled bookings excluded`} />
                  <div className="mt-4">
                    <BookingsChart days={stats.days} />
                  </div>
                </Card>
                <Card>
                  <CardHeader title="Booking outcomes" description={`${stats.recent30.length} bookings in the last 30 days`} />
                  {stats.recent30.length === 0 ? (
                    <p className="mt-6 text-sm text-taupe">No bookings in the last 30 days.</p>
                  ) : (
                    <>
                      <div className="mt-5 flex h-3 gap-[2px] overflow-hidden rounded-pill" aria-hidden>
                        {stats.statusMix.filter((s) => s.count > 0).map((s) => (
                          <span
                            key={s.status}
                            className={
                              s.status === "completed" ? "bg-success" : s.status === "confirmed" ? "bg-info" : s.status === "pending" ? "bg-warning" : "bg-danger/70"
                            }
                            style={{ flexGrow: s.count }}
                          />
                        ))}
                      </div>
                      <ul className="mt-5 space-y-3">
                        {stats.statusMix.map((s) => (
                          <li key={s.status} className="flex items-center justify-between gap-3 text-sm">
                            <StatusBadge status={s.status} />
                            <span className="flex items-baseline gap-2">
                              <span className="font-mono text-ink">{s.count}</span>
                              <span className="w-10 text-right text-xs text-taupe">
                                {Math.round((s.count / stats.recent30.length) * 100)}%
                              </span>
                            </span>
                          </li>
                        ))}
                      </ul>
                    </>
                  )}
                </Card>
              </div>

              {/* Services + team */}
              <div className="grid gap-4 lg:grid-cols-2">
                <Card>
                  <CardHeader
                    title="Most booked services"
                    description="Last 90 days"
                    action={<Link href="/admin/services" className="text-[13px] font-medium text-accent hover:underline">Manage</Link>}
                  />
                  {stats.topServices.length === 0 ? (
                    <p className="mt-6 text-sm text-taupe">No bookings in the last 90 days.</p>
                  ) : (
                    <ul className="mt-5 space-y-4">
                      {stats.topServices.map((s) => {
                        const max = stats.topServices[0].count;
                        const svc = serviceById.get(s.id);
                        return (
                          <li key={s.id}>
                            <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
                              <span className="truncate font-medium text-ink">{s.name}</span>
                              <span className="shrink-0 text-xs text-taupe">
                                <span className="font-mono text-ink">{s.count}</span> {s.count === 1 ? "booking" : "bookings"}{svc ? ` · ${formatCurrency(svc.price)}` : ""}
                              </span>
                            </div>
                            <div className="h-2 overflow-hidden rounded-pill bg-surface">
                              <div className="h-full rounded-pill bg-accent" style={{ width: `${(s.count / max) * 100}%` }} />
                            </div>
                          </li>
                        );
                      })}
                    </ul>
                  )}
                </Card>
                <Card>
                  <CardHeader
                    title="Team this week"
                    description="Appointments booked for the next 7 days"
                    action={<Link href="/admin/staff" className="text-[13px] font-medium text-accent hover:underline">Team</Link>}
                  />
                  {stats.teamLoad.length === 0 ? (
                    <p className="mt-6 text-sm text-taupe">Add team members to see their schedules.</p>
                  ) : (
                    <ul className="mt-4 divide-y divide-hairline">
                      {stats.teamLoad.map(({ staff: s, count }) => (
                        <li key={s.id} className="flex items-center gap-3 py-2.5">
                          <Avatar name={s.name} src={s.photo_url} size="md" />
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-sm font-medium text-ink">{s.name}</span>
                            <span className="block truncate text-xs text-taupe">{s.bio || "Team member"}</span>
                          </span>
                          <span className="text-right">
                            <span className="block font-serif text-2xl font-semibold leading-none text-ink">{count}</span>
                            <span className="text-2xs text-taupe">{count === 1 ? "booking" : "bookings"}</span>
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </Card>
              </div>
            </>
          )}

          {/* Shortcuts */}
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
            {[
              { href: "/admin/clients", label: "Clients", text: "Booking history per client", icon: Contact },
              { href: "/admin/services", label: "Services", text: `${services.length} on your menu`, icon: Scissors },
              { href: "/admin/staff", label: "Team", text: `${staff.length} team ${staff.length === 1 ? "member" : "members"}`, icon: UsersRound },
              { href: "/admin/gallery", label: "Gallery", text: "Photos on your public page", icon: Images },
              { href: "/admin/content", label: "Page content", text: "About and contact details", icon: FileText },
            ].map((item) => (
              <Card as={Link} key={item.href} href={item.href} interactive className="group flex items-center gap-3 p-4">
                <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-sm bg-surface text-accent transition-colors group-hover:bg-accent group-hover:text-champagne">
                  <item.icon className="h-4 w-4" aria-hidden />
                </span>
                <span className="min-w-0">
                  <span className="block text-sm font-semibold text-ink">{item.label}</span>
                  <span className="block truncate text-xs text-taupe">{item.text}</span>
                </span>
              </Card>
            ))}
          </div>
        </>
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
