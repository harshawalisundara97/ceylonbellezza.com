"use client";

import { statusMeta } from "@/components/ui/StatusBadge";
import { cn } from "@/components/ui/cn";
import { DashboardBooking, StaffMember, sortByTime } from "@/lib/adminData";
import { addDays, formatDate, formatTime, isSameDay } from "@/lib/salonTime";
import { BLOCK_TONE } from "./DayCalendar";

interface WeekCalendarProps {
  monday: Date;
  bookings: DashboardBooking[];
  staff: StaffMember[];
  onSelectBooking: (booking: DashboardBooking) => void;
  onSelectDay: (day: Date) => void;
}

/** Seven days across, one row for each stylist. */
export default function WeekCalendar({ monday, bookings, staff, onSelectBooking, onSelectDay }: WeekCalendarProps) {
  const days = Array.from({ length: 7 }, (_, i) => addDays(monday, i));
  const today = new Date();
  const rows = staff
    .map((s) => ({ id: s.id, name: s.name, archived: s.archived, bookings: bookings.filter((b) => b.staff_id === s.id) }))
    .filter((row) => !row.archived || row.bookings.length > 0);
  const unassigned = bookings.filter((b) => !staff.some((s) => s.id === b.staff_id));
  if (unassigned.length > 0) rows.push({ id: "unassigned", name: "Any stylist", archived: false, bookings: unassigned });

  return (
    <div className="overflow-x-auto rounded-lg border border-line/80 bg-card shadow-xs scrollbar-thin">
      <table className="w-full min-w-[980px] table-fixed border-collapse">
        <caption className="sr-only">Bookings of the week by stylist</caption>
        <thead>
          <tr className="border-b border-line/80">
            <th scope="col" className="sticky left-0 z-10 w-32 bg-card px-3 text-left text-xs font-medium text-taupe">Stylist</th>
            {days.map((day) => (
              <th key={day.getTime()} scope="col" className="border-l border-hairline p-1">
                <button
                  type="button"
                  onClick={() => onSelectDay(day)}
                  aria-label={`Open ${formatDate(day, { weekday: "long", day: "numeric", month: "long" })}`}
                  className={cn("w-full rounded-sm px-2 py-1.5 text-left hover:bg-surface", isSameDay(day, today) ? "text-accent" : "text-ink")}
                >
                  <span className="block text-xs font-medium">{formatDate(day, { weekday: "short" })}</span>
                  <span className="block font-serif text-xl font-semibold leading-tight">{formatDate(day, { day: "numeric" })}</span>
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.id} className="border-b border-hairline align-top last:border-b-0">
              <th scope="row" className="sticky left-0 z-10 break-words bg-card px-3 py-3 text-left text-sm font-semibold text-ink">{row.name}</th>
              {days.map((day) => (
                <td key={day.getTime()} className="h-20 border-l border-hairline p-1">
                  <ul className="space-y-1">
                    {sortByTime(row.bookings.filter((b) => isSameDay(new Date(b.scheduled_at), day))).map((b) => (
                      <li key={b.id}>
                        <button
                          type="button"
                          onClick={() => onSelectBooking(b)}
                          aria-label={`${formatTime(b.scheduled_at)} ${b.customer_name}, ${b.service_name}, ${statusMeta(b.status).label}`}
                          className={cn("block w-full rounded-[0.4rem] border border-l-[3px] border-line/60 px-2 py-1 text-left", BLOCK_TONE[b.status])}
                        >
                          <span className="block font-mono text-[11px] text-taupe">{formatTime(b.scheduled_at)}–{formatTime(b.ends_at)}</span>
                          <span className="block truncate text-[13px] font-semibold">{b.customer_name}</span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
