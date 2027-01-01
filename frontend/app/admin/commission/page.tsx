"use client";

import { useCallback, useEffect, useState } from "react";
import { UsersRound } from "lucide-react";
import { adminFetch } from "@/lib/adminApi";
import { formatMoney } from "@/lib/format";
import PeriodPicker, { periodQuery, thisMonth } from "@/components/admin/PeriodPicker";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Input from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";

interface Earned {
  staff_id: string;
  name: string;
  sales: number;
  earned: number;
  taken_back: number;
  due: number;
}

interface Rate {
  id: string;
  name: string;
  /** Null for a service that uses the stylist's own rate. */
  percent: number | null;
  archived: boolean;
}

interface Rates {
  staff: Rate[];
  services: Rate[];
}

function RateRow({ rate, optional, onSave }: { rate: Rate; optional?: boolean; onSave: (percent: number | null) => Promise<void> }) {
  const saved = rate.percent === null ? "" : String(rate.percent);
  const [value, setValue] = useState(saved);
  const [busy, setBusy] = useState(false);
  return (
    <li>
      <form
        className="flex flex-wrap items-center gap-3 px-5 py-3"
        onSubmit={async (event) => {
          event.preventDefault();
          setBusy(true);
          await onSave(value === "" ? null : Number(value));
          setBusy(false);
        }}
      >
        <label htmlFor={`rate-${rate.id}`} className="min-w-0 flex-1 basis-40 break-words text-sm font-medium text-ink">
          {rate.name} {rate.archived && <Badge variant="neutral">Archived</Badge>}
        </label>
        <span className="flex items-center gap-2 text-sm text-taupe">
          <Input id={`rate-${rate.id}`} type="number" min={0} max={100} step="0.01" className="w-24" required={!optional} placeholder={optional ? "Own" : undefined} value={value} onChange={(e) => setValue(e.target.value)} />
          %
        </span>
        <Button type="submit" size="sm" variant="secondary" disabled={value === saved} loading={busy} aria-label={`Save the rate of ${rate.name}`}>Save</Button>
      </form>
    </li>
  );
}

export default function CommissionPage() {
  const [days, setDays] = useState(thisMonth);
  const [earned, setEarned] = useState<Earned[] | null>(null);
  const [rates, setRates] = useState<Rates | null>(null);
  const [error, setError] = useState<string | null>(null);
  const { showToast } = useToast();

  const load = useCallback(async () => {
    setError(null);
    try {
      const [team, set] = await Promise.all([
        adminFetch<Earned[]>(`/dashboard/commission?${periodQuery(days)}`),
        adminFetch<Rates>("/dashboard/commission/rates"),
      ]);
      setEarned(team);
      setRates(set);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load commission. Check your connection and try again.");
    }
  }, [days]);

  useEffect(() => {
    load();
  }, [load]);

  const save = (kind: "staff" | "services", rate: Rate) => async (percent: number | null) => {
    try {
      await adminFetch(`/dashboard/commission/rates/${kind}/${rate.id}`, { method: "PUT", body: JSON.stringify({ percent }) });
      setRates((all) => all && { ...all, [kind]: all[kind].map((r) => (r.id === rate.id ? { ...r, percent } : r)) });
      showToast(`Saved. It counts for sales from now on.`, "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Couldn't save. Try again.", "error");
    }
  };

  const list = "divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs";
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Money" title="Commission" description="Each stylist's share of the price of their services and extras, after discounts. It is earned on the day of the sale, also when the client pays later. Products earn none. When you pay it out, add it to your expenses." />
      <PeriodPicker value={days} onChange={setDays} />
      {error && <ErrorState message={error} onRetry={load} />}
      {(!earned || !rates) && !error && <Skeleton className="h-72 rounded-lg" />}
      {earned && rates && !error && (
        <>
          {earned.length === 0 ? (
            <EmptyState icon={UsersRound} title="No commission in these days" description="It appears here once you record payments for bookings with a stylist." />
          ) : (
            <ul className={list}>
              {earned.map((row) => (
                <li key={row.staff_id} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-1 px-5 py-4">
                  <div>
                    <p className="font-medium text-ink">{row.name}</p>
                    <p className="text-[13px] text-taupe">{row.sales} {row.sales === 1 ? "sale" : "sales"}{row.taken_back > 0 && `, ${formatMoney(row.earned)} earned, ${formatMoney(row.taken_back)} taken back with refunds`}</p>
                  </div>
                  <p className="font-serif text-2xl font-semibold tabular text-ink">{formatMoney(row.due)}</p>
                </li>
              ))}
            </ul>
          )}
          <div className="grid items-start gap-6 lg:grid-cols-2">
            <section aria-labelledby="staff-rates">
              <h2 id="staff-rates" className="font-serif text-xl font-semibold text-ink">Stylists</h2>
              <p className="mb-3 mt-1 text-sm text-taupe">A new rate counts for sales from now on. Earlier ones stay as they are.</p>
              <ul className={list}>{rates.staff.map((rate) => <RateRow key={rate.id} rate={rate} onSave={save("staff", rate)} />)}</ul>
            </section>
            <section aria-labelledby="service-rates">
              <h2 id="service-rates" className="font-serif text-xl font-semibold text-ink">Services</h2>
              <p className="mb-3 mt-1 text-sm text-taupe">Leave empty to use the stylist&rsquo;s own rate.</p>
              <ul className={list}>{rates.services.map((rate) => <RateRow key={rate.id} rate={rate} optional onSave={save("services", rate)} />)}</ul>
            </section>
          </div>
        </>
      )}
    </div>
  );
}
