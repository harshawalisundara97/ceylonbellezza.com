"use client";

import { FormEvent, useEffect, useState } from "react";
import { AdminApiError } from "@/lib/adminApi";
import { formatDate, fromIsoDate, toIsoDate } from "@/lib/salonTime";
import { fetchTax, removePlannedTax, saveTax, TaxEntry, TaxSettings } from "@/lib/tax";
import Button from "@/components/ui/Button";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Skeleton from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";

const day = (iso: string) => formatDate(fromIsoDate(iso), { day: "numeric", month: "long", year: "numeric" });
const says = (entry: TaxEntry) => (entry.rate ? `${entry.rate}% included in your prices, number ${entry.registration_number}` : "No tax on receipts");

/** For owners of salons that are registered for tax. */
export default function TaxForm() {
  const { showToast } = useToast();
  const [tax, setTax] = useState<TaxSettings | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [busy, setBusy] = useState(false);
  const [on, setOn] = useState(false);
  const [rate, setRate] = useState("");
  const [number, setNumber] = useState("");
  const [from, setFrom] = useState(() => toIsoDate(new Date()));

  useEffect(() => {
    let current = true;
    fetchTax()
      .then((saved) => {
        if (!current) return;
        setTax(saved);
        setOn(saved.now !== null);
        setRate(saved.now ? String(saved.now.rate) : "");
        setNumber(saved.now?.registration_number ?? "");
      })
      .catch(() => current && setFailed(true));
    return () => {
      current = false;
    };
  }, [attempt]);

  if (failed) {
    return <ErrorState message="Couldn't load your tax settings." onRetry={() => { setFailed(false); setAttempt((n) => n + 1); }} />;
  }
  if (!tax) return <Skeleton className="h-64 max-w-2xl rounded-lg" />;

  const today = toIsoDate(new Date());
  const planned = tax.entries.filter((entry) => entry.starts_on > today).reverse();

  async function run(change: () => Promise<TaxSettings>, done: string) {
    setBusy(true);
    try {
      setTax(await change());
      showToast(done, "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't save. Try again.", "error");
    } finally {
      setBusy(false);
    }
  }

  function save(event: FormEvent) {
    event.preventDefault();
    run(() => saveTax({ starts_on: from, rate: on ? rate.trim() : "0", registration_number: on ? number.trim() : "" }), "Tax settings saved");
  }

  return (
    <form onSubmit={save} aria-labelledby="tax-heading" className="max-w-2xl space-y-4 rounded-lg border border-line/80 bg-card p-5 shadow-xs sm:p-7">
      <div>
        <h2 id="tax-heading" className="text-[15px] font-semibold text-ink">Tax on receipts</h2>
        <p className="mt-1 text-sm text-taupe">
          Only if your salon is registered for tax. Clients pay the same prices; the receipt shows how much of them is tax. Ask your accountant which
          rate to use.
        </p>
      </div>
      <p className="text-sm text-ink"><span className="font-semibold">Now:</span> {tax.now ? says(tax.now) : "No tax on receipts"}</p>
      {planned.length > 0 && (
        <ul className="space-y-2 text-sm text-ink" aria-label="Planned changes">
          {planned.map((entry) => (
            <li key={entry.starts_on} className="flex flex-wrap items-center justify-between gap-2">
              <span className="min-w-0 break-words"><span className="font-semibold">From {day(entry.starts_on)}:</span> {says(entry)}</span>
              <Button variant="ghost" disabled={busy} aria-label={`Remove the change from ${day(entry.starts_on)}`} onClick={() => run(() => removePlannedTax(entry.starts_on), "Removed")}>Remove</Button>
            </li>
          ))}
        </ul>
      )}
      <label className="flex items-start gap-2.5 text-sm text-ink">
        <input type="checkbox" className="mt-0.5 h-4 w-4 shrink-0 accent-accent" checked={on} onChange={(e) => setOn(e.target.checked)} />
        My prices include tax
      </label>
      {on && (
        <div className="grid gap-4 sm:grid-cols-[1fr_2fr]">
          <Field label="Tax rate (%)" htmlFor="tax-rate">
            <Input id="tax-rate" required type="number" min="0.01" max="100" step="0.01" inputMode="decimal" value={rate} onChange={(e) => setRate(e.target.value)} />
          </Field>
          <Field label="Tax registration number" htmlFor="tax-number">
            <Input id="tax-number" required maxLength={30} pattern="[A-Za-z0-9 \/.\-]+" title="Letters, numbers, spaces and - / ." value={number} onChange={(e) => setNumber(e.target.value)} />
          </Field>
        </div>
      )}
      <Field label="From" htmlFor="tax-from" hint="Receipts you have already given don't change.">
        <Input id="tax-from" required type="date" min={today} value={from} onChange={(e) => setFrom(e.target.value)} />
      </Field>
      <Button type="submit" loading={busy}>Save tax settings</Button>
    </form>
  );
}
