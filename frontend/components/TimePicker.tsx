"use client";

import { useEffect, useState } from "react";
import { CalendarX2, ChevronLeft, ChevronRight, Clock3 } from "lucide-react";
import { FreeTimes } from "@/lib/types";
import { addDays, formatDate, formatTime, fromIsoDate, minutesOfDay, startOfDay, toIsoDate } from "@/lib/salonTime";
import Button from "@/components/ui/Button";
import Skeleton from "@/components/ui/Skeleton";
import { cn } from "@/components/ui/cn";
import { useT } from "@/lib/i18n/client";
import { msg } from "@/lib/i18n/core";

const DAYS_SHOWN = 7;

const PARTS_OF_DAY = [
  { label: msg("Morning"), from: 0, to: 12 * 60 },
  { label: msg("Afternoon"), from: 12 * 60, to: 17 * 60 },
  { label: msg("Evening"), from: 17 * 60, to: 24 * 60 },
];

const focusRing = "has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-champagne-dark has-[:focus-visible]:ring-offset-2";

interface TimePickerProps {
  /** Fetches the free times. Must keep its identity between renders (useCallback). */
  loadTimes: (from: string, days: number) => Promise<FreeTimes>;
  value: string;
  onChange: (startsAt: string) => void;
}

/** Shows the salon's free times a week at a time. Give it a new `key` to reload them. */
export default function TimePicker({ loadTimes, value, onChange }: TimePickerProps) {
  const t = useT();
  const [firstDay, setFirstDay] = useState(() => toIsoDate(new Date()));
  const [day, setDay] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  // The question each answer belongs to, so an old answer is never shown for a new week.
  const query = `${firstDay}|${attempt}`;
  const [answer, setAnswer] = useState<{ query: string; free: FreeTimes | null } | null>(null);

  useEffect(() => {
    let current = true;
    loadTimes(firstDay, DAYS_SHOWN)
      .then((free) => current && setAnswer({ query, free }))
      .catch(() => current && setAnswer({ query, free: null }));
    return () => {
      current = false;
    };
  }, [loadTimes, firstDay, query]);

  const loading = answer?.query !== query;
  const free = loading ? null : answer.free;

  if (!loading && !free) {
    return (
      <div className="mt-4 rounded-md border border-danger/20 bg-danger-light p-4 text-sm text-danger" role="alert">
        <p>{t("We couldn’t load the free times.")}</p>
        <Button variant="secondary" size="sm" className="mt-3" onClick={() => setAttempt((n) => n + 1)}>{t("Try again")}</Button>
      </div>
    );
  }

  if (free && !free.takes_bookings) {
    return (
      <p className="mt-4 rounded-md border border-line bg-surface/60 p-4 text-sm text-taupe" role="status">
        {t("This salon isn’t taking online bookings yet. Please contact them directly.")}
      </p>
    );
  }

  const days = free?.days ?? [];
  const openDays = days.filter((d) => d.times.length > 0);
  const shown = openDays.find((d) => d.date === day) ?? openDays[0] ?? null;
  const start = fromIsoDate(firstDay);
  const isFirstWeek = start <= startOfDay(new Date());
  const isLastWeek = free ? toIsoDate(addDays(start, DAYS_SHOWN)) > free.last_date : false;

  function move(direction: 1 | -1) {
    setFirstDay(toIsoDate(addDays(start, direction * DAYS_SHOWN)));
    setDay(null);
    onChange("");
  }

  return (
    <div className="mt-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-medium text-ink" aria-live="polite">
          {t.date(start, { day: "numeric", month: "short" })} – {t.date(addDays(start, DAYS_SHOWN - 1), { day: "numeric", month: "short" })}
        </p>
        <div className="flex gap-1">
          <Button variant="ghost" size="sm" onClick={() => move(-1)} disabled={isFirstWeek} aria-label={t("Earlier dates")}><ChevronLeft className="h-4 w-4" aria-hidden /></Button>
          <Button variant="ghost" size="sm" onClick={() => move(1)} disabled={loading || isLastWeek} aria-label={t("Later dates")}><ChevronRight className="h-4 w-4" aria-hidden /></Button>
        </div>
      </div>

      {loading ? (
        <div className="mt-3" role="status">
          <span className="sr-only">{t("Loading free times")}</span>
          <div className="grid grid-cols-4 gap-2 sm:grid-cols-7">
            {Array.from({ length: DAYS_SHOWN }, (_, i) => <Skeleton key={i} className="h-16 rounded-md" />)}
          </div>
          <Skeleton className="mt-4 h-24 rounded-md" />
        </div>
      ) : (
        <>
          <div className="mt-3 grid grid-cols-4 gap-2 sm:grid-cols-7" role="radiogroup" aria-label={t("Day")}>
            {days.map((d) => {
              const active = d.date === shown?.date;
              const none = d.times.length === 0;
              return (
                <label
                  key={d.date}
                  className={cn(
                    "relative flex flex-col items-center rounded-md border py-2 text-center transition-colors",
                    focusRing,
                    none ? "cursor-not-allowed border-hairline bg-surface/50 text-taupe" : "cursor-pointer",
                    !none && (active ? "border-accent bg-accent text-white" : "border-line text-ink hover:border-accent/40")
                  )}
                >
                  <input
                    type="radio"
                    name="booking-day"
                    className="sr-only"
                    checked={active}
                    disabled={none}
                    onChange={() => {
                      setDay(d.date);
                      onChange("");
                    }}
                  />
                  <span className="text-xs">{t.date(fromIsoDate(d.date), { weekday: "short" })}</span>
                  <span className="font-serif text-xl font-semibold leading-tight">{t.date(fromIsoDate(d.date), { day: "numeric" })}</span>
                  <span className={cn("text-[11px]", active ? "text-white/80" : "text-taupe")}>{none ? t("None free") : t("{count} free", { count: d.times.length })}</span>
                </label>
              );
            })}
          </div>

          {shown ? (
            <div className="mt-5 space-y-4" role="radiogroup" aria-label={t("Time on {day}", { day: t.date(fromIsoDate(shown.date), { weekday: "long", day: "numeric", month: "long" }) })}>
              {PARTS_OF_DAY.map((part) => {
                const times = shown.times.filter((time) => {
                  const minutes = minutesOfDay(new Date(time));
                  return minutes >= part.from && minutes < part.to;
                });
                if (times.length === 0) return null;
                return (
                  <div key={part.label}>
                    <p className="mb-2 flex items-center gap-1.5 text-xs text-taupe"><Clock3 className="h-3 w-3" aria-hidden /> {t(part.label)}</p>
                    <div className="grid grid-cols-4 gap-2 sm:grid-cols-6">
                      {times.map((time) => (
                        <label
                          key={time}
                          className={cn(
                            "relative cursor-pointer rounded-sm border py-2.5 text-center font-mono text-[13px] transition-colors",
                            focusRing,
                            time === value ? "border-accent bg-accent text-white" : "border-line text-ink hover:border-accent/40"
                          )}
                        >
                          <input type="radio" name="booking-time" className="sr-only" checked={time === value} onChange={() => onChange(time)} />
                          {formatTime(time)}
                        </label>
                      ))}
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <p className="mt-4 flex items-center gap-2 rounded-md border border-line bg-surface/60 p-4 text-sm text-taupe" role="status">
              <CalendarX2 className="h-4 w-4 shrink-0" aria-hidden />
              {t("No free times in these days.")} {!isLastWeek && t("Try later dates.")}
            </p>
          )}
        </>
      )}
      <p className="mt-3 text-xs text-taupe">{t("Times are in Sri Lanka.")}</p>
    </div>
  );
}
