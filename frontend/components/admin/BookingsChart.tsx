"use client";

import { formatDate } from "@/lib/salonTime";
import { useState } from "react";
import { cn } from "@/components/ui/cn";

export interface DayCount {
  date: Date;
  count: number;
  future: boolean;
  today: boolean;
}

/**
 * Bookings per day (cancelled excluded). One measure, one hue: past days are
 * solid forest, scheduled days use a hatched fill of the same hue, so the
 * split does not rely on colour alone.
 */
export default function BookingsChart({ days }: { days: DayCount[] }) {
  const [hover, setHover] = useState<number | null>(null);
  const max = Math.max(1, ...days.map((d) => d.count));
  const niceMax = max <= 4 ? 4 : Math.ceil(max / 4) * 4;
  const ticks = [0, niceMax / 2, niceMax];
  const hovered = hover !== null ? days[hover] : null;
  const todayIndex = days.findIndex((d) => d.today);

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-x-5 gap-y-1 text-xs text-taupe">
        <span className="inline-flex items-center gap-1.5">
          <span className="h-2.5 w-2.5 rounded-[3px] bg-accent" aria-hidden /> Past days
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span
            className="h-2.5 w-2.5 rounded-[3px] ring-1 ring-inset ring-accent/50"
            style={{ backgroundImage: "repeating-linear-gradient(135deg, rgb(var(--color-accent) / 0.55) 0 1.5px, transparent 1.5px 4px)" }}
            aria-hidden
          />
          Scheduled
        </span>
      </div>
      <div className="relative flex gap-3">
        {/* y-axis */}
        <div className="relative h-48 w-6 shrink-0 font-mono text-[10px] text-taupe">
          {ticks.map((t) => (
            <span key={t} className="absolute right-0 -translate-y-1/2" style={{ bottom: `calc(${(t / niceMax) * 100}% - 0.5em)` }}>
              {t}
            </span>
          ))}
        </div>
        <div className="relative h-48 flex-1">
          {ticks.map((t) => (
            <div key={t} className="absolute inset-x-0 border-t border-hairline" style={{ bottom: `${(t / niceMax) * 100}%` }} aria-hidden />
          ))}
          <div className="absolute inset-0 flex items-end gap-[2px]" onMouseLeave={() => setHover(null)}>
            {days.map((d, i) => {
              const h = (d.count / niceMax) * 100;
              return (
                <div
                  key={i}
                  className="group relative flex h-full flex-1 items-end justify-center"
                  onMouseEnter={() => setHover(i)}
                  onFocus={() => setHover(i)}
                  onBlur={() => setHover(null)}
                  tabIndex={0}
                  aria-label={`${formatDate(d.date, { weekday: "short", day: "numeric", month: "short" })}: ${d.count} bookings${d.future ? " scheduled" : ""}`}
                >
                  {hover === i && <div className="absolute inset-y-0 -inset-x-px rounded-sm bg-ink/[0.04]" aria-hidden />}
                  <div
                    className={cn(
                      "relative w-full max-w-[26px] rounded-t-[4px] transition-opacity",
                      d.future ? "ring-1 ring-inset ring-accent/50" : "bg-accent",
                      hover !== null && hover !== i && "opacity-60"
                    )}
                    style={{
                      height: d.count === 0 ? 0 : `max(${h}%, 3px)`,
                      backgroundImage: d.future
                        ? "repeating-linear-gradient(135deg, rgb(var(--color-accent) / 0.55) 0 1.5px, transparent 1.5px 4px)"
                        : undefined,
                    }}
                  />
                  {d.today && <span className="absolute -bottom-[3px] h-[3px] w-3 rounded-full bg-champagne" aria-hidden />}
                </div>
              );
            })}
          </div>
          {hovered && hover !== null && (
            <div
              className="pointer-events-none absolute z-10 -translate-x-1/2 rounded-sm border border-line bg-card px-3 py-2 text-xs shadow-md"
              style={{
                left: `clamp(60px, ${((hover + 0.5) / days.length) * 100}%, calc(100% - 60px))`,
                bottom: `calc(${(hovered.count / niceMax) * 100}% + 10px)`,
              }}
              role="tooltip"
            >
              <p className="whitespace-nowrap font-medium text-ink">
                {formatDate(hovered.date, { weekday: "short", day: "numeric", month: "short" })}
                {hovered.today && " · Today"}
              </p>
              <p className="whitespace-nowrap text-taupe">
                <span className="font-mono text-ink">{hovered.count}</span> {hovered.future ? "scheduled" : hovered.count === 1 ? "booking" : "bookings"}
              </p>
            </div>
          )}
        </div>
      </div>
      {/* x-axis: first day, today, last day */}
      <div className="relative ml-9 mt-2 h-4 font-mono text-[10px] text-taupe">
        <span className="absolute left-0">{days[0] && formatDate(days[0].date, { day: "numeric", month: "short" })}</span>
        {todayIndex > 1 && todayIndex < days.length - 2 && (
          <span
            className="absolute -translate-x-1/2 font-sans font-medium text-ink"
            style={{ left: `${((todayIndex + 0.5) / days.length) * 100}%` }}
          >
            Today
          </span>
        )}
        <span className="absolute right-0">{days.length > 0 && formatDate(days[days.length - 1].date, { day: "numeric", month: "short" })}</span>
      </div>
    </div>
  );
}
