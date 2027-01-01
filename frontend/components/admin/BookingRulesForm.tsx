"use client";

import { FormEvent, useEffect, useState } from "react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import type { BookingRules } from "@/lib/types";
import Button from "@/components/ui/Button";
import { cn } from "@/components/ui/cn";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import { controlClasses } from "@/components/ui/Input";
import Skeleton from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";

const HOURS = [0, 1, 2, 4, 8, 12, 24, 48, 72, 168];
const DAYS = [7, 14, 30, 60, 90, 180, 365];

function before(hours: number, none: string) {
  if (hours === 0) return none;
  if (hours >= 48 && hours % 24 === 0) return `${hours / 24} days before`;
  return hours === 1 ? "1 hour before" : `${hours} hours before`;
}

/** The usual choices, and what is saved if it is another one. */
const choices = (usual: number[], saved: number) => [...new Set([...usual, saved])].sort((a, b) => a - b);

export default function BookingRulesForm() {
  const { showToast } = useToast();
  const [rules, setRules] = useState<BookingRules | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    let current = true;
    adminFetch<BookingRules>("/dashboard/booking-rules")
      .then((saved) => current && setRules(saved))
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
    };
  }, [attempt]);

  if (failed) {
    return <ErrorState message="Couldn't load your booking rules." onRetry={() => { setFailed(false); setAttempt((n) => n + 1); }} />;
  }
  if (!rules) return <Skeleton className="h-64 max-w-2xl rounded-lg" />;

  const nothingLeft = rules.days_ahead * 24 - rules.notice_hours < 24;
  const select = (key: "notice_hours" | "days_ahead" | "change_notice_hours") => ({
    id: `rule-${key}`,
    className: cn(controlClasses, "h-10"),
    value: rules[key],
    onChange: (e: { target: { value: string } }) => setRules({ ...rules, [key]: Number(e.target.value) }),
  });

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      setRules(await adminFetch<BookingRules>("/dashboard/booking-rules", { method: "PUT", body: JSON.stringify(rules) }));
      showToast("Booking rules saved", "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't save. Try again.", "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={save} className="max-w-2xl space-y-4 rounded-lg border border-line/80 bg-card p-5 shadow-xs sm:p-7">
      <div>
        <h2 className="text-[15px] font-semibold text-ink">Online booking rules</h2>
        <p className="mt-1 text-sm text-taupe">Clients see these before they book. Bookings you enter yourself are not held to them.</p>
      </div>
      <Field label="Clients can book until" htmlFor="rule-notice_hours" error={nothingLeft ? "Clients couldn't book anything. Choose a shorter time here or a longer one below." : undefined}>
        <select {...select("notice_hours")}>
          {choices(HOURS, rules.notice_hours).map((hours) => <option key={hours} value={hours}>{before(hours, "The appointment starts")}</option>)}
        </select>
      </Field>
      <Field label="How far ahead they can book" htmlFor="rule-days_ahead">
        <select {...select("days_ahead")}>
          {choices(DAYS, rules.days_ahead).map((days) => <option key={days} value={days}>{days} days</option>)}
        </select>
      </Field>
      <Field label="They can cancel or move online until" htmlFor="rule-change_notice_hours" hint="After that, they are asked to call you. This also counts for bookings you already have.">
        <select {...select("change_notice_hours")}>
          {choices(HOURS, rules.change_notice_hours).map((hours) => <option key={hours} value={hours}>{before(hours, "The appointment starts")}</option>)}
        </select>
      </Field>
      <label className="flex items-start gap-2.5 text-sm text-ink">
        <input
          type="checkbox"
          className="mt-0.5 h-4 w-4 shrink-0 accent-accent"
          aria-describedby="rule-automatic-hint"
          checked={rules.confirms_automatically}
          onChange={(e) => setRules({ ...rules, confirms_automatically: e.target.checked })}
        />
        Confirm online bookings automatically
      </label>
      <p id="rule-automatic-hint" className="-mt-2 pl-[26px] text-xs text-taupe">
        You still get an email for each one, and can cancel it. Requests already waiting still need your answer.
      </p>
      <Button type="submit" loading={saving} disabled={nothingLeft}>Save rules</Button>
    </form>
  );
}
