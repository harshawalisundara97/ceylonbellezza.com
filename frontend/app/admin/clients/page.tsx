"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { CalendarClock, Contact, Mail, Phone, Repeat, Wallet, XCircle, ChevronLeft } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { AdminService, ClientSummary, DashboardBooking, deriveClients, fetchBookingHistory, formatDate, formatTime } from "@/lib/adminData";
import { formatCurrency } from "@/lib/format";
import { PageHeader } from "@/components/ui/PageHeading";
import SearchInput from "@/components/ui/SearchInput";
import SegmentedControl from "@/components/ui/SegmentedControl";
import Avatar from "@/components/ui/Avatar";
import StatusBadge from "@/components/ui/StatusBadge";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Badge from "@/components/ui/Badge";
import { cn } from "@/components/ui/cn";
import BookingDetailModal from "@/app/admin/bookings/BookingDetailModal";

type Sort = "name" | "recent" | "visits";

function ClientStat({ icon: Icon, label, value }: { icon: typeof Repeat; label: string; value: React.ReactNode }) {
  return (
    <div className="rounded-md border border-line/70 bg-card p-3.5">
      <p className="flex items-center gap-1.5 text-xs text-taupe">
        <Icon className="h-3.5 w-3.5" aria-hidden /> {label}
      </p>
      <p className="mt-1.5 font-serif text-2xl font-semibold leading-none text-ink">{value}</p>
    </div>
  );
}

export default function ClientsPage() {
  const [bookings, setBookings] = useState<DashboardBooking[]>([]);
  const [services, setServices] = useState<AdminService[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<Sort>("recent");
  const [activeKey, setActiveKey] = useState<string | null>(null);
  const [selectedBooking, setSelectedBooking] = useState<DashboardBooking | null>(null);
  const detailRef = useRef<HTMLDivElement>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [b, s] = await Promise.all([fetchBookingHistory(730, 365), adminFetch<AdminService[]>("/dashboard/services")]);
      setBookings(b);
      setServices(s);
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Couldn't load clients. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    const fromUrl = new URLSearchParams(window.location.search).get("client");
    if (fromUrl) setActiveKey(fromUrl);
  }, [load]);

  const serviceById = useMemo(() => new Map(services.map((s) => [s.id, s])), [services]);
  const priceById = useMemo(() => new Map(services.map((s) => [s.id, s.price])), [services]);
  const clients = useMemo(() => deriveClients(bookings, priceById), [bookings, priceById]);

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = clients.filter((c) => !q || `${c.name} ${c.email} ${c.phone}`.toLowerCase().includes(q));
    const latest = (c: ClientSummary) => new Date(c.bookings[c.bookings.length - 1].scheduled_at).getTime();
    if (sort === "recent") return [...list].sort((a, b) => latest(b) - latest(a));
    if (sort === "visits") return [...list].sort((a, b) => b.visits - a.visits || a.name.localeCompare(b.name));
    return list;
  }, [clients, query, sort]);

  const active = clients.find((c) => c.key === activeKey) ?? null;

  function selectClient(key: string) {
    setActiveKey(key);
    const url = new URL(window.location.href);
    url.searchParams.set("client", key);
    window.history.replaceState(null, "", url.toString());
    if (window.innerWidth < 1024) requestAnimationFrame(() => detailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  }

  const returning = clients.filter((c) => c.visits >= 2).length;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Appointments"
        title="Clients"
        description="Everyone who has booked with you, with their visit history. Clients are grouped by email address from their bookings."
      />

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : loading ? (
        <div className="grid gap-4 lg:grid-cols-[380px_1fr]">
          <Skeleton className="h-[520px] rounded-lg" />
          <Skeleton className="h-[520px] rounded-lg" />
        </div>
      ) : clients.length === 0 ? (
        <EmptyState icon={Contact} title="No clients yet" description="When someone books through your public page, they'll appear here with their full booking history." />
      ) : (
        <div className="grid items-start gap-4 lg:grid-cols-[380px_1fr]">
          {/* List */}
          <section className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs lg:sticky lg:top-20">
            <div className="space-y-3 border-b border-hairline p-4">
              <div className="flex items-baseline justify-between">
                <p className="text-sm font-semibold text-ink">
                  {clients.length} clients <span className="font-normal text-taupe">· {returning} returning</span>
                </p>
              </div>
              <SearchInput label="Search clients" placeholder="Name, email or phone" value={query} onChange={setQuery} />
              <SegmentedControl<Sort>
                label="Sort clients"
                size="sm"
                value={sort}
                onChange={setSort}
                options={[
                  { value: "recent", label: "Recent" },
                  { value: "visits", label: "Most visits" },
                  { value: "name", label: "A–Z" },
                ]}
              />
            </div>
            {visible.length === 0 ? (
              <p className="p-6 text-center text-sm text-taupe">No clients match &ldquo;{query}&rdquo;.</p>
            ) : (
              <ul className="max-h-[560px] divide-y divide-hairline overflow-y-auto scrollbar-thin">
                {visible.map((c) => {
                  const isActive = c.key === activeKey;
                  return (
                    <li key={c.key}>
                      <button
                        type="button"
                        onClick={() => selectClient(c.key)}
                        aria-current={isActive || undefined}
                        className={cn(
                          "relative flex w-full items-center gap-3 px-4 py-3 text-left transition-colors",
                          isActive ? "bg-accent-light/60" : "hover:bg-surface/60"
                        )}
                      >
                        {isActive && <span className="absolute inset-y-2 left-0 w-[3px] rounded-r bg-accent" aria-hidden />}
                        <Avatar name={c.name} size="md" />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-semibold text-ink">{c.name}</span>
                          <span className="block truncate text-xs text-taupe">
                            {c.nextVisit
                              ? `Next visit ${formatDate(c.nextVisit, { day: "numeric", month: "short" })}`
                              : c.lastVisit
                                ? `Last visit ${formatDate(c.lastVisit, { day: "numeric", month: "short" })}`
                                : `${c.bookings.length} ${c.bookings.length === 1 ? "booking" : "bookings"}`}
                          </span>
                        </span>
                        {c.visits >= 2 && <Badge variant="champagne">{c.visits} visits</Badge>}
                      </button>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          {/* Detail */}
          <div ref={detailRef} className="scroll-mt-20">
            {!active ? (
              <EmptyState icon={Contact} title="Select a client" description="Choose someone from the list to see their contact details and every booking they've made." className="min-h-[420px] justify-center" />
            ) : (
              <section className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
                <div className="relative bg-forest px-6 pb-6 pt-6 text-white">
                  <span className="absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-transparent via-champagne/60 to-transparent" aria-hidden />
                  <button type="button" onClick={() => setActiveKey(null)} className="mb-3 inline-flex items-center gap-1 text-xs text-white/60 hover:text-white lg:hidden">
                    <ChevronLeft className="h-3.5 w-3.5" aria-hidden /> All clients
                  </button>
                  <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
                    <Avatar name={active.name} size="xl" className="ring-white/10" />
                    <div className="min-w-0 flex-1">
                      <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-champagne">
                        Client since {formatDate(active.firstSeen, { month: "long", year: "numeric" })}
                      </p>
                      <h2 className="mt-1 truncate font-serif text-[2rem] font-semibold leading-tight">{active.name}</h2>
                      <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-white/75">
                        <a href={`tel:${active.phone.replace(/\s+/g, "")}`} className="inline-flex items-center gap-1.5 hover:text-white">
                          <Phone className="h-3.5 w-3.5" aria-hidden /> <span className="font-mono text-[13px]">{active.phone}</span>
                        </a>
                        <a href={`mailto:${active.email}`} className="inline-flex min-w-0 items-center gap-1.5 hover:text-white">
                          <Mail className="h-3.5 w-3.5 shrink-0" aria-hidden /> <span className="truncate">{active.email}</span>
                        </a>
                      </div>
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-3 border-b border-hairline bg-surface/50 p-4 sm:grid-cols-4">
                  <ClientStat icon={Repeat} label="Completed visits" value={active.visits} />
                  <ClientStat icon={CalendarClock} label="Upcoming" value={active.upcoming} />
                  <ClientStat icon={XCircle} label="Cancelled" value={active.cancelled} />
                  <ClientStat icon={Wallet} label="Completed value" value={<span className="text-xl">{formatCurrency(active.spend)}</span>} />
                </div>

                <div className="p-5">
                  <h3 className="text-[15px] font-semibold text-ink">Booking history</h3>
                  <p className="text-[13px] text-taupe">Newest first · select a booking to manage it</p>
                  <ul className="mt-4 divide-y divide-hairline rounded-md border border-line/70">
                    {[...active.bookings].reverse().map((b) => {
                      const svc = serviceById.get(b.service_id);
                      const d = new Date(b.scheduled_at);
                      return (
                        <li key={b.id}>
                          <button type="button" onClick={() => setSelectedBooking(b)} className="flex w-full items-center gap-4 px-4 py-3 text-left transition-colors hover:bg-surface/60">
                            <span className="flex w-12 shrink-0 flex-col items-center rounded-sm border border-line/70 bg-card py-1 text-center leading-none">
                              <span className="text-2xs font-semibold uppercase tracking-wider text-champagne">{d.toLocaleDateString("en-GB", { month: "short" })}</span>
                              <span className="mt-0.5 font-serif text-xl font-semibold text-ink">{d.getDate()}</span>
                            </span>
                            <span className="min-w-0 flex-1">
                              <span className="block truncate text-sm font-medium text-ink">{b.service_name}</span>
                              <span className="block truncate text-xs text-taupe">
                                <span className="font-mono">{formatTime(b.scheduled_at)}</span> · {d.getFullYear()} · {b.staff_name ?? "Any stylist"}
                                {svc ? ` · ${formatCurrency(svc.price)}` : ""}
                              </span>
                            </span>
                            <StatusBadge status={b.status} />
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                </div>
              </section>
            )}
          </div>
        </div>
      )}

      <BookingDetailModal
        booking={selectedBooking}
        durationMinutes={selectedBooking ? serviceById.get(selectedBooking.service_id)?.duration_minutes : undefined}
        price={selectedBooking ? serviceById.get(selectedBooking.service_id)?.price : undefined}
        onClose={() => setSelectedBooking(null)}
        onStatusChanged={(u) => setBookings((prev) => prev.map((b) => (b.id === u.id ? u : b)))}
      />
    </div>
  );
}
