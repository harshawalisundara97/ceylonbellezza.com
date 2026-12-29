"use client";

import { useEffect, useMemo, useState } from "react";
import Avatar from "@/components/ui/Avatar";
import { statusMeta } from "@/components/ui/StatusBadge";
import { cn } from "@/components/ui/cn";
import { Availability, DashboardBooking, StaffMember } from "@/lib/adminData";
import { weekday, formatTime, isSameDay, minutesOfDay } from "@/lib/salonTime";

const PX_PER_HOUR = 72;
const DEFAULT_START = 8;
const DEFAULT_END = 20;

export const BLOCK_TONE: Record<DashboardBooking["status"], string> = {
  pending: "border-l-warning bg-warning-light/90 hover:bg-warning-light text-ink",
  confirmed: "border-l-info bg-info-light/90 hover:bg-info-light text-ink",
  completed: "border-l-success bg-success-light/90 hover:bg-success-light text-ink",
  no_show: "border-l-taupe bg-surface text-taupe hover:bg-hairline",
  cancelled: "border-l-danger/60 bg-card text-taupe line-through decoration-taupe/50 hover:bg-danger-light/40",
};

function hhmmToMinutes(value: string): number {
  const [h, m] = value.split(":").map(Number);
  return h * 60 + (m || 0);
}

interface DayCalendarProps {
  date: Date;
  bookings: DashboardBooking[];
  staff: StaffMember[];
  availability: Map<string, Availability[]>;
  onSelectBooking: (booking: DashboardBooking) => void;
}

/**
 * Staff-by-time day view. Blocks are sized by the length booked and
 * hours outside each person's working hours are shaded.
 */
export default function DayCalendar({ date, bookings, staff, availability, onSelectBooking }: DayCalendarProps) {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 60_000);
    return () => window.clearInterval(timer);
  }, []);

  const { startHour, endHour } = useMemo(() => {
    let start = DEFAULT_START;
    let end = DEFAULT_END;
    for (const b of bookings) {
      const startMin = minutesOfDay(new Date(b.scheduled_at));
      const endMin = startMin + b.duration_minutes;
      start = Math.min(start, Math.floor(startMin / 60));
      end = Math.max(end, Math.ceil(endMin / 60));
    }
    return { startHour: Math.max(0, start), endHour: Math.min(24, end) };
  }, [bookings]);

  const hours = Array.from({ length: endHour - startHour }, (_, i) => startHour + i);
  const gridHeight = (endHour - startHour) * PX_PER_HOUR;
  const toPx = (minutes: number) => ((minutes - startHour * 60) / 60) * PX_PER_HOUR;

  const unassigned = bookings.filter((b) => !b.staff_id || !staff.some((s) => s.id === b.staff_id));
  const columns: Array<{ id: string; name: string; photo: string | null; bookings: DashboardBooking[]; hours?: Availability[] }> = [
    ...staff.filter((s) => !s.archived || bookings.some((b) => b.staff_id === s.id)).map((s) => ({
      id: s.id,
      name: s.name,
      photo: s.photo_url,
      bookings: bookings.filter((b) => b.staff_id === s.id),
      hours: (availability.get(s.id) ?? []).filter((a) => a.day_of_week === weekday(date)),
    })),
  ];
  if (unassigned.length > 0) {
    columns.push({ id: "__unassigned__", name: "Any stylist", photo: null, bookings: unassigned });
  }

  const nowMinutes = minutesOfDay(now);
  const showNow = isSameDay(now, date) && nowMinutes >= startHour * 60 && nowMinutes < endHour * 60;
  const nowTop = toPx(nowMinutes);

  return (
    <div className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
      <div className="overflow-x-auto scrollbar-thin">
        <div className="relative flex min-w-full w-max">
          {/* Time gutter */}
          <div className="sticky left-0 z-20 w-16 shrink-0 border-r border-hairline bg-card">
            <div className="h-[68px] border-b border-line/80" />
            <div className="relative" style={{ height: gridHeight }}>
              {hours.map((hour) => (
                <span
                  key={hour}
                  className="absolute right-2.5 -translate-y-1/2 font-mono text-[11px] text-taupe"
                  style={{ top: (hour - startHour) * PX_PER_HOUR }}
                >
                  {hour === startHour ? "" : `${String(hour).padStart(2, "0")}:00`}
                </span>
              ))}
            </div>
          </div>

          {columns.map((column) => {
            const working = column.hours ?? [];
            const knownSchedule = column.id !== "__unassigned__" && (availability.get(column.id)?.length ?? 0) > 0;
            const active = column.bookings.filter((b) => b.status !== "cancelled").length;
            return (
              <div key={column.id} className="min-w-[220px] flex-1 border-r border-hairline last:border-r-0">
                <div className="flex h-[68px] items-center gap-3 border-b border-line/80 px-3.5">
                  <Avatar name={column.name} src={column.photo} size="md" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold text-ink">{column.name}</p>
                    <p className="text-xs text-taupe">
                      {active} {active === 1 ? "appointment" : "appointments"}
                      {knownSchedule && working.length === 0 && " · day off"}
                    </p>
                  </div>
                </div>
                <div className="relative" style={{ height: gridHeight }}>
                  {/* Off-hours shading: the whole column, minus working windows */}
                  {knownSchedule && (
                    <div
                      className="absolute inset-0"
                      style={{
                        backgroundImage:
                          "repeating-linear-gradient(135deg, rgb(var(--color-surface)) 0 6px, rgb(var(--color-bg)) 6px 12px)",
                      }}
                      aria-hidden
                    />
                  )}
                  {working.map((slot) => {
                    const top = Math.max(0, toPx(hhmmToMinutes(slot.start_time)));
                    const bottom = Math.min(gridHeight, toPx(hhmmToMinutes(slot.end_time)));
                    if (bottom <= top) return null;
                    return <div key={slot.id} className="absolute inset-x-0 bg-card" style={{ top, height: bottom - top }} aria-hidden />;
                  })}

                  {hours.map((hour) => (
                    <div key={hour} className="absolute inset-x-0" style={{ top: (hour - startHour) * PX_PER_HOUR }} aria-hidden>
                      <div className="border-t border-hairline" />
                      <div className="border-t border-dashed border-hairline/70" style={{ marginTop: PX_PER_HOUR / 2 - 1 }} />
                    </div>
                  ))}

                  {column.bookings.map((booking) => {
                    const startMin = minutesOfDay(new Date(booking.scheduled_at));
                    const duration = booking.duration_minutes;
                    const top = toPx(startMin);
                    const height = Math.max(26, (duration / 60) * PX_PER_HOUR - 3);
                    const compact = height < 50;
                    return (
                      <button
                        key={booking.id}
                        type="button"
                        onClick={() => onSelectBooking(booking)}
                        className={cn(
                          "absolute left-1.5 right-1.5 overflow-hidden rounded-[0.5rem] border border-l-[3px] border-line/60 px-2.5 text-left shadow-xs transition-[box-shadow,transform] hover:z-10 hover:shadow-md focus-visible:z-10",
                          compact ? "flex items-center gap-2 py-0.5" : "py-1.5",
                          BLOCK_TONE[booking.status]
                        )}
                        style={{ top: top + 1, height }}
                        aria-label={`${formatTime(booking.scheduled_at)} ${booking.customer_name}, ${booking.service_name}, ${statusMeta(booking.status).label}`}
                      >
                        <span className="font-mono text-[11px] text-taupe no-underline">{formatTime(booking.scheduled_at)}</span>
                        <span className={cn("block truncate text-[13px] font-semibold", compact && "inline")}>{booking.customer_name}</span>
                        {!compact && <span className="block truncate text-xs text-taupe">{booking.service_name} · {duration} min</span>}
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })}
          {showNow && (
            <div className="pointer-events-none absolute left-16 right-0 z-10 flex items-center" style={{ top: 68 + nowTop - 4 }} aria-hidden>
              <span className="-ml-1 h-2 w-2 rounded-full bg-danger" />
              <span className="h-px flex-1 bg-danger/70" />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
