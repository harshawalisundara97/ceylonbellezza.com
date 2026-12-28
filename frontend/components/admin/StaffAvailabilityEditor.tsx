"use client";

import { useEffect, useState } from "react";
import { Copy, Store } from "lucide-react";
import Button from "@/components/ui/Button";
import Avatar from "@/components/ui/Avatar";
import Skeleton from "@/components/ui/Skeleton";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";
import type { Availability } from "@/lib/adminData";
import type { DayHours } from "@/lib/types";
import { WEEKDAYS as DAY_LABELS } from "@/lib/weekdays";

interface StaffOption {
  id: string;
  name: string;
  photo_url?: string | null;
}

interface DayRow {
  dayOfWeek: number;
  available: boolean;
  startTime: string;
  endTime: string;
  existingId: string | null;
}

/** The first entry in the list: the opening hours of the salon itself. */
const SALON = "salon";

function buildRows(existing: (DayHours & { id?: string })[]): DayRow[] {
  return DAY_LABELS.map((_, dayOfWeek) => {
    const match = existing.find((a) => a.day_of_week === dayOfWeek);
    return match
      ? { dayOfWeek, available: true, startTime: match.start_time, endTime: match.end_time, existingId: match.id ?? null }
      : { dayOfWeek, available: false, startTime: "09:00", endTime: "17:00", existingId: null };
  });
}

interface StaffAvailabilityEditorProps {
  staff: StaffOption[];
  onSaved?: (staffId: string, availability: Availability[]) => void;
}

const timeInput =
  "h-9 rounded-sm border border-line bg-card px-2 font-mono text-[13px] text-ink focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/10";

export default function StaffAvailabilityEditor({ staff, onSaved }: StaffAvailabilityEditorProps) {
  const [selectedStaffId, setSelectedStaffId] = useState(SALON);
  const [rows, setRows] = useState<DayRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const { showToast } = useToast();

  const forSalon = selectedStaffId === SALON;

  useEffect(() => {
    setLoading(true);
    adminFetch<DayHours[]>(forSalon ? "/dashboard/hours" : `/dashboard/staff/${selectedStaffId}/availability`)
      .then((data) => setRows(buildRows(data)))
      .catch((err) => {
        const message = err instanceof AdminApiError ? err.message : "Couldn't load working hours";
        showToast(message, "error");
      })
      .finally(() => setLoading(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedStaffId]);

  function updateRow(dayOfWeek: number, patch: Partial<DayRow>) {
    setRows((prev) => prev.map((row) => (row.dayOfWeek === dayOfWeek ? { ...row, ...patch } : row)));
  }

  function copyMondayToWeekdays() {
    const monday = rows[0];
    if (!monday) return;
    setRows((prev) =>
      prev.map((row) =>
        row.dayOfWeek >= 1 && row.dayOfWeek <= 4
          ? { ...row, available: monday.available, startTime: monday.startTime, endTime: monday.endTime }
          : row
      )
    );
  }

  const invalid = rows.some((r) => r.available && r.endTime <= r.startTime);

  async function handleSave() {
    if (invalid) return;
    setSaving(true);
    try {
      if (forSalon) {
        const days = rows
          .filter((r) => r.available)
          .map((r) => ({ day_of_week: r.dayOfWeek, start_time: r.startTime, end_time: r.endTime }));
        const saved = await adminFetch<DayHours[]>("/dashboard/hours", { method: "PUT", body: JSON.stringify({ days }) });
        setRows(buildRows(saved));
        showToast("Opening hours saved", "success");
        return;
      }
      for (const row of rows) {
        if (row.available && !row.existingId) {
          await adminFetch(`/dashboard/staff/${selectedStaffId}/availability`, {
            method: "POST",
            body: JSON.stringify({ day_of_week: row.dayOfWeek, start_time: row.startTime, end_time: row.endTime }),
          });
        } else if (row.available && row.existingId) {
          await adminFetch(`/dashboard/staff/${selectedStaffId}/availability/${row.existingId}`, {
            method: "PUT",
            body: JSON.stringify({ day_of_week: row.dayOfWeek, start_time: row.startTime, end_time: row.endTime }),
          });
        } else if (!row.available && row.existingId) {
          await adminFetch(`/dashboard/staff/${selectedStaffId}/availability/${row.existingId}`, {
            method: "DELETE",
          });
        }
      }
      const refreshed = await adminFetch<Availability[]>(`/dashboard/staff/${selectedStaffId}/availability`);
      setRows(buildRows(refreshed));
      onSaved?.(selectedStaffId, refreshed);
      showToast("Working hours saved", "success");
    } catch (err) {
      const message = err instanceof AdminApiError ? err.message : "Couldn't save working hours. Try again.";
      showToast(message, "error");
    } finally {
      setSaving(false);
    }
  }

  const selected = staff.find((s) => s.id === selectedStaffId);
  const totalHours = rows
    .filter((r) => r.available && r.endTime > r.startTime)
    .reduce((sum, r) => {
      const [sh, sm] = r.startTime.split(":").map(Number);
      const [eh, em] = r.endTime.split(":").map(Number);
      return sum + (eh * 60 + em - (sh * 60 + sm)) / 60;
    }, 0);

  return (
    <div className="grid items-start gap-4 lg:grid-cols-[260px_1fr]">
      <ul className="flex gap-2 overflow-x-auto no-scrollbar lg:flex-col lg:gap-1 lg:overflow-visible" aria-label="Choose whose hours to edit">
        <li className="shrink-0">
          <button
            type="button"
            onClick={() => setSelectedStaffId(SALON)}
            aria-current={forSalon || undefined}
            className={cn(
              "flex w-full items-center gap-3 rounded-md border px-3 py-2.5 text-left text-sm transition-colors",
              forSalon ? "border-accent/30 bg-card font-semibold text-ink shadow-xs" : "border-transparent text-taupe hover:bg-card/70 hover:text-ink"
            )}
          >
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-accent-light text-accent">
              <Store className="h-4 w-4" aria-hidden />
            </span>
            <span className="truncate">Salon opening hours</span>
          </button>
        </li>
        {staff.map((member) => {
          const active = member.id === selectedStaffId;
          return (
            <li key={member.id} className="shrink-0">
              <button
                type="button"
                onClick={() => setSelectedStaffId(member.id)}
                aria-current={active || undefined}
                className={cn(
                  "flex w-full items-center gap-3 rounded-md border px-3 py-2.5 text-left text-sm transition-colors",
                  active ? "border-accent/30 bg-card font-semibold text-ink shadow-xs" : "border-transparent text-taupe hover:bg-card/70 hover:text-ink"
                )}
              >
                <Avatar name={member.name} src={member.photo_url} size="sm" />
                <span className="truncate">{member.name}</span>
              </button>
            </li>
          );
        })}
      </ul>

      <div className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline px-5 py-4">
          <div>
            <h2 className="font-serif text-2xl font-semibold text-ink">{forSalon ? "Salon opening hours" : selected?.name}</h2>
            <p className="text-[13px] text-taupe">
              {loading ? "Loading…" : `${rows.filter((r) => r.available).length} ${forSalon ? "open" : "working"} days · ${Math.round(totalHours * 10) / 10} hours a week`}
            </p>
          </div>
          <Button variant="ghost" size="sm" onClick={copyMondayToWeekdays} disabled={loading}>
            <Copy className="h-3.5 w-3.5" aria-hidden /> Copy Monday to Tue–Fri
          </Button>
        </div>

        {loading ? (
          <div className="space-y-2 p-5">
            {DAY_LABELS.map((d) => (
              <Skeleton key={d} className="h-12 rounded-md" />
            ))}
          </div>
        ) : (
          <ul className="divide-y divide-hairline">
            {rows.map((row) => {
              const bad = row.available && row.endTime <= row.startTime;
              return (
                <li key={row.dayOfWeek} className={cn("flex flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3", !row.available && "bg-surface/40")}>
                  <label className="flex w-40 cursor-pointer items-center gap-3 text-sm font-medium text-ink">
                    <span className="relative inline-flex">
                      <input
                        type="checkbox"
                        className="peer sr-only"
                        checked={row.available}
                        onChange={(e) => updateRow(row.dayOfWeek, { available: e.target.checked })}
                      />
                      <span className="h-5 w-9 rounded-pill bg-line transition-colors peer-checked:bg-accent peer-focus-visible:ring-2 peer-focus-visible:ring-champagne peer-focus-visible:ring-offset-2" />
                      <span className="absolute left-0.5 top-0.5 h-4 w-4 rounded-full bg-white shadow-xs transition-transform peer-checked:translate-x-4" />
                    </span>
                    {DAY_LABELS[row.dayOfWeek]}
                  </label>
                  {row.available ? (
                    <div className="flex items-center gap-2">
                      <input
                        type="time"
                        aria-label={`${DAY_LABELS[row.dayOfWeek]} start`}
                        value={row.startTime}
                        onChange={(e) => updateRow(row.dayOfWeek, { startTime: e.target.value })}
                        className={timeInput}
                      />
                      <span className="text-sm text-taupe">to</span>
                      <input
                        type="time"
                        aria-label={`${DAY_LABELS[row.dayOfWeek]} end`}
                        value={row.endTime}
                        onChange={(e) => updateRow(row.dayOfWeek, { endTime: e.target.value })}
                        className={cn(timeInput, bad && "border-danger")}
                        aria-invalid={bad || undefined}
                      />
                      {bad && <span className="text-xs text-danger">End must be after start</span>}
                    </div>
                  ) : (
                    <span className="text-sm text-taupe">{forSalon ? "Closed" : "Day off"}</span>
                  )}
                </li>
              );
            })}
          </ul>
        )}
        <p className="border-t border-hairline px-5 py-3 text-[13px] text-taupe">
          {forSalon
            ? "Shown on your public page. Clients can only book inside these hours."
            : "Clients can book this person when they are working and the salon is open. With no days set, they follow the salon's opening hours."}
        </p>
        <div className="flex items-center justify-end gap-3 border-t border-hairline bg-surface/50 px-5 py-3">
          {invalid && <p className="mr-auto text-xs text-danger">Fix the highlighted times to save.</p>}
          <Button onClick={handleSave} loading={saving} disabled={loading || invalid}>
            {forSalon ? "Save opening hours" : "Save working hours"}
          </Button>
        </div>
      </div>
    </div>
  );
}
