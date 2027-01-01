"use client";

import { useCallback, useEffect, useState } from "react";
import { CalendarClock, ChevronLeft, Mail, Phone, Repeat, UserX, Wallet } from "lucide-react";
import type { DashboardBooking } from "@/lib/adminData";
import { ClientDetail, downloadClient, eraseClient, fetchClient, fetchClientBookings, mergeClients, saveClientNotes } from "@/lib/clientRecords";
import { formatDate, formatTime } from "@/lib/salonTime";
import { formatCurrency } from "@/lib/format";
import { useAdminSalon } from "@/components/admin/AdminSalonContext";
import Avatar from "@/components/ui/Avatar";
import Button from "@/components/ui/Button";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Skeleton from "@/components/ui/Skeleton";
import StatusBadge from "@/components/ui/StatusBadge";
import Textarea from "@/components/ui/Textarea";
import { useToast } from "@/components/ui/Toast";
import ClientPackages from "./ClientPackages";
import BookingDetailModal from "@/app/admin/bookings/BookingDetailModal";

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

interface ClientDetailPanelProps {
  clientId: string;
  onBack: () => void;
  /** Something the list shows has changed. */
  onChanged: () => void;
}

/** Give it a `key` of the client, so nothing of the previous one stays. */
export default function ClientDetailPanel({ clientId, onBack, onChanged }: ClientDetailPanelProps) {
  const { salon } = useAdminSalon();
  const canEdit = salon !== null && salon.your_role !== "stylist";
  const { showToast } = useToast();
  const [erasing, setErasing] = useState(false);
  const [client, setClient] = useState<ClientDetail | null>(null);
  const [bookings, setBookings] = useState<DashboardBooking[]>([]);
  const [total, setTotal] = useState(0);
  const [notes, setNotes] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [selected, setSelected] = useState<DashboardBooking | null>(null);
  const [merging, setMerging] = useState<ClientDetail["possible_duplicates"][number] | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [detail, history] = await Promise.all([fetchClient(clientId), fetchClientBookings(clientId, 0)]);
      setClient(detail);
      setNotes(detail.notes);
      setBookings(history.bookings);
      setTotal(history.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load this client. Check your connection and try again.");
    }
  }, [clientId]);

  useEffect(() => {
    load();
  }, [load]);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    try {
      await action();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "That didn't work. Try again.", "error");
    } finally {
      setBusy(false);
    }
  }

  const more = () =>
    run(async () => {
      const page = await fetchClientBookings(clientId, bookings.length);
      setBookings((shown) => [...shown, ...page.bookings.filter((b) => !shown.some((s) => s.id === b.id))]);
      setTotal(page.total);
    });

  const saveNotes = () =>
    run(async () => {
      const saved = await saveClientNotes(clientId, notes);
      setClient(saved);
      setNotes(saved.notes);
      showToast("Notes saved", "success");
    });

  const merge = () =>
    run(async () => {
      if (!merging) return;
      try {
        await mergeClients(clientId, merging.id);
        showToast("The two records are now one", "success");
        await load();
        onChanged();
      } finally {
        setMerging(null);
      }
    });

  const erase = () =>
    run(async () => {
      try {
        await eraseClient(clientId);
        showToast("The client's data is deleted", "success");
        onBack();
        onChanged();
      } finally {
        setErasing(false);
      }
    });

  if (error) return <ErrorState message={error} onRetry={load} />;
  if (!client) return <Skeleton className="h-[520px] rounded-lg" />;

  return (
    <section className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs" aria-label={client.name}>
      <div className="relative bg-forest px-6 pb-6 pt-6 text-white">
        <button type="button" onClick={onBack} className="mb-3 inline-flex items-center gap-1 text-xs text-white/60 hover:text-white lg:hidden">
          <ChevronLeft className="h-3.5 w-3.5" aria-hidden /> All clients
        </button>
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
          <Avatar name={client.name} size="xl" className="ring-white/10" />
          <div className="min-w-0 flex-1">
            <p className="text-xs text-white/70">{client.first_seen ? `Client since ${formatDate(client.first_seen, { month: "long", year: "numeric" })}` : "No bookings yet"}</p>
            <h2 className="mt-1 break-words font-serif text-[2rem] font-semibold leading-tight">{client.name}</h2>
            <div className="mt-2 flex flex-wrap gap-x-5 gap-y-1 text-sm text-white/75">
              <a href={`tel:${client.phone.replace(/\s+/g, "")}`} className="inline-flex items-center gap-1.5 hover:text-white">
                <Phone className="h-3.5 w-3.5" aria-hidden /> <span className="font-mono text-[13px]">{client.phone}</span>
              </a>
              {client.email && (
                <a href={`mailto:${client.email}`} className="inline-flex min-w-0 items-center gap-1.5 hover:text-white">
                  <Mail className="h-3.5 w-3.5 shrink-0" aria-hidden /> <span className="truncate">{client.email}</span>
                </a>
              )}
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 border-b border-hairline bg-surface/50 p-4 sm:grid-cols-4">
        <ClientStat icon={Repeat} label="Completed visits" value={client.visits} />
        <ClientStat icon={CalendarClock} label="Upcoming" value={client.upcoming} />
        <ClientStat icon={UserX} label="No-shows" value={client.no_shows} />
        <ClientStat icon={Wallet} label="Completed value" value={<span className="text-xl">{formatCurrency(client.completed_value)}</span>} />
      </div>

      {client.possible_duplicates.length > 0 && (
        <div className="border-b border-hairline p-5">
          <h3 className="text-[15px] font-semibold text-ink">The same phone number</h3>
          <ul className="mt-2 space-y-2">
            {client.possible_duplicates.map((other) => (
              <li key={other.id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <span className="min-w-0 break-words text-ink">{other.name} <span className="text-taupe">{other.email || other.phone}</span></span>
                <Button variant="secondary" size="sm" onClick={() => setMerging(other)}>Same person</Button>
              </li>
            ))}
          </ul>
        </div>
      )}

      <div className="border-b border-hairline p-5">
        {canEdit ? (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              saveNotes();
            }}
          >
            <Field label="Notes" htmlFor="client-notes" hint="Such as colour formulas or allergies. Your team can read them; the client can't.">
              <Textarea id="client-notes" rows={3} maxLength={5000} value={notes} onChange={(e) => setNotes(e.target.value)} />
            </Field>
            {notes !== client.notes && <Button type="submit" size="sm" className="mt-3" loading={busy}>Save notes</Button>}
          </form>
        ) : (
          <>
            <h3 className="text-[15px] font-semibold text-ink">Notes</h3>
            <p className="mt-1 whitespace-pre-line break-words text-sm text-ink">{client.notes || "No notes yet."}</p>
          </>
        )}
      </div>

      <div className="p-5">
        <h3 className="text-[15px] font-semibold text-ink">Booking history</h3>
        <ul className="mt-4 divide-y divide-hairline rounded-md border border-line/70">
          {bookings.map((b) => (
            <li key={b.id}>
              <button type="button" onClick={() => setSelected(b)} className="flex w-full items-center gap-4 px-4 py-3 text-left transition-colors hover:bg-surface/60">
                <span className="flex w-12 shrink-0 flex-col items-center rounded-sm border border-line/70 bg-card py-1 text-center leading-none">
                  <span className="text-2xs font-semibold text-champagne-dark">{formatDate(b.scheduled_at, { month: "short" })}</span>
                  <span className="mt-0.5 font-serif text-xl font-semibold text-ink">{formatDate(b.scheduled_at, { day: "numeric" })}</span>
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-sm font-medium text-ink">{b.service_name}</span>
                  <span className="block truncate text-xs text-taupe">
                    {formatTime(b.scheduled_at)}, {formatDate(b.scheduled_at, { year: "numeric" })}, {b.staff_name ?? "Any stylist"}, {formatCurrency(b.price)}
                  </span>
                </span>
                <StatusBadge status={b.status} />
              </button>
            </li>
          ))}
        </ul>
        {bookings.length < total && <Button variant="secondary" size="sm" className="mt-4" loading={busy} onClick={more}>Show more</Button>}
      </div>

      {canEdit && <ClientPackages clientId={clientId} clientName={client.name} />}

      {canEdit && (
        <div className="flex flex-wrap items-center gap-3 border-t border-hairline p-5">
          <p className="mr-auto text-sm text-taupe">When a client asks for their data</p>
          <Button variant="secondary" size="sm" disabled={busy} onClick={() => run(() => downloadClient(clientId))}>Download a copy</Button>
          {salon.your_role === "owner" && <Button variant="danger-ghost" size="sm" disabled={busy} onClick={() => setErasing(true)}>Delete client</Button>}
        </div>
      )}

      <ConfirmDialog
        open={erasing}
        title={`Delete everything about ${client.name}?`}
        description="Their name, contact details, notes, reviews and unused packages are removed for good. Past visits and payments stay in your reports without a name. This can't be undone."
        confirmLabel="Delete client"
        loading={busy}
        onConfirm={erase}
        onCancel={() => setErasing(false)}
      />
      <BookingDetailModal
        booking={selected}
        onClose={() => setSelected(null)}
        onChanged={() => {
          load();
          onChanged();
        }}
      />
      <ConfirmDialog
        open={merging !== null}
        title="Join these two records?"
        description={merging && <>All bookings and notes of {merging.name}{merging.email && ` (${merging.email})`} move to {client.name}, and so will their later bookings. This can&rsquo;t be undone.</>}
        confirmLabel="Join records"
        loading={busy}
        onConfirm={merge}
        onCancel={() => setMerging(null)}
      />
    </section>
  );
}
