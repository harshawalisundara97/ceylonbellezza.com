"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { CalendarOff, Trash2 } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { StaffMember, TimeOff } from "@/lib/adminData";
import { formatDate, fromIsoDate, toIsoDate } from "@/lib/salonTime";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Input, { controlClasses } from "@/components/ui/Input";
import Skeleton from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";

type Kind = "days" | "hours" | "daily";

const day = (iso: string) => formatDate(fromIsoDate(iso), { weekday: "short", day: "numeric", month: "short", year: "numeric" });

function describe(off: TimeOff): string {
  const days = off.last_day === null ? `Every day from ${day(off.first_day)}` : off.first_day === off.last_day ? day(off.first_day) : `${day(off.first_day)} to ${day(off.last_day)}`;
  return off.start_time ? `${days}, ${off.start_time}–${off.end_time}` : `${days}, all day`;
}

/** Leave, breaks and holidays, for one person or the whole salon. */
export default function TimeOffEditor({ staff }: { staff: StaffMember[] }) {
  const { showToast } = useToast();
  const today = toIsoDate(new Date());
  const [entries, setEntries] = useState<TimeOff[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({ staff_id: "", kind: "days" as Kind, first_day: today, last_day: today, start_time: "12:00", end_time: "13:00", note: "" });
  const [saving, setSaving] = useState(false);
  const [removing, setRemoving] = useState<string | null>(null);
  const [affected, setAffected] = useState<string[]>([]);

  const load = useCallback(async () => {
    setError(null);
    try {
      setEntries(await adminFetch<TimeOff[]>("/dashboard/time-off"));
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Couldn't load time off. Check your connection and try again.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function add(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setAffected([]);
    try {
      const wholeDays = form.kind === "days";
      const saved = await adminFetch<TimeOff & { bookings_affected: string[] }>("/dashboard/time-off", {
        method: "POST",
        body: JSON.stringify({
          staff_id: form.staff_id || null,
          first_day: form.first_day,
          last_day: form.kind === "daily" ? null : wholeDays ? form.last_day : form.first_day,
          start_time: wholeDays ? null : form.start_time,
          end_time: wholeDays ? null : form.end_time,
          note: form.note,
        }),
      });
      setAffected(saved.bookings_affected);
      setForm({ ...form, note: "" });
      showToast("Time off added", "success");
      await load();
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't add it. Try again.", "error");
    } finally {
      setSaving(false);
    }
  }

  async function remove(off: TimeOff) {
    setRemoving(off.id);
    try {
      await adminFetch<void>(`/dashboard/time-off/${off.id}`, { method: "DELETE" });
      showToast("Removed. This time can be booked again.", "success");
      await load();
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't remove it. Try again.", "error");
    } finally {
      setRemoving(null);
    }
  }

  const who = (id: string | null) => (id ? staff.find((s) => s.id === id)?.name ?? "Team member" : "Whole salon");
  const set = (key: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value });

  return (
    <div className="grid items-start gap-6 lg:grid-cols-[340px_1fr]">
      <form onSubmit={add} className="space-y-4 rounded-lg border border-line/80 bg-card p-5 shadow-xs">
        <h2 className="font-serif text-2xl font-semibold text-ink">Add time off</h2>
        <Field label="Who" htmlFor="off-who">
          <select id="off-who" className={cn(controlClasses, "h-10")} value={form.staff_id} onChange={set("staff_id")}>
            <option value="">Whole salon</option>
            {staff.filter((s) => !s.archived).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </Field>
        <Field label="What" htmlFor="off-kind">
          <select id="off-kind" className={cn(controlClasses, "h-10")} value={form.kind} onChange={set("kind")}>
            <option value="days">Whole days, such as leave or a holiday</option>
            <option value="hours">Some hours on one day</option>
            <option value="daily">A break every day</option>
          </select>
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label={form.kind === "days" ? "First day" : form.kind === "daily" ? "Starting" : "Day"} htmlFor="off-first">
            <Input
              id="off-first" type="date" required min={today} value={form.first_day}
              onChange={(e) => setForm({ ...form, first_day: e.target.value, last_day: form.last_day < e.target.value ? e.target.value : form.last_day })}
            />
          </Field>
          {form.kind === "days" && (
            <Field label="Last day" htmlFor="off-last">
              <Input id="off-last" type="date" required min={form.first_day} value={form.last_day} onChange={set("last_day")} />
            </Field>
          )}
        </div>
        {form.kind !== "days" && (
          <div className="grid grid-cols-2 gap-3">
            <Field label="From" htmlFor="off-start"><Input id="off-start" type="time" required value={form.start_time} onChange={set("start_time")} /></Field>
            <Field label="Until" htmlFor="off-end"><Input id="off-end" type="time" required value={form.end_time} onChange={set("end_time")} /></Field>
          </div>
        )}
        <Field label="Note" htmlFor="off-note" optional hint="Only you see this.">
          <Input id="off-note" maxLength={100} value={form.note} onChange={set("note")} />
        </Field>
        <Button type="submit" loading={saving}>Add time off</Button>
        {affected.length > 0 && (
          <p role="alert" className="rounded-md bg-warning-light p-3 text-sm text-ink">
            {affected.length === 1 ? "One booking is" : `${affected.length} bookings are`} already in this time: {affected.join(", ")}. Move or cancel {affected.length === 1 ? "it" : "them"} on the Bookings page.
          </p>
        )}
      </form>

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : !entries ? (
        <Skeleton className="h-64 rounded-lg" />
      ) : entries.length === 0 ? (
        <EmptyState icon={CalendarOff} title="No time off planned" description="Clients can't book during time off. Opening and working hours are on the Hours tab." />
      ) : (
        <ul className="divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs">
          {entries.map((off) => (
            <li key={off.id} className="flex items-center gap-4 px-5 py-3.5">
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium text-ink">{who(off.staff_id)}{off.note && <span className="font-normal text-taupe"> · {off.note}</span>}</p>
                <p className="text-[13px] text-taupe">{describe(off)}</p>
              </div>
              <Button variant="danger-ghost" size="sm" loading={removing === off.id} onClick={() => remove(off)} aria-label={`Remove time off: ${who(off.staff_id)}, ${describe(off)}`}>
                <Trash2 className="h-3.5 w-3.5" aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
