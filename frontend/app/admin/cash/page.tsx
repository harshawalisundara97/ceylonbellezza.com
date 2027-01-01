"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Banknote } from "lucide-react";
import { adminFetch } from "@/lib/adminApi";
import { formatMoney } from "@/lib/format";
import { formatTime, formatWhen } from "@/lib/salonTime";
import { fromCents, toCents } from "@/lib/sales";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import StatCard from "@/components/ui/StatCard";
import { useToast } from "@/components/ui/Toast";

interface Drawer {
  id: string;
  opened_at: string;
  opening: number;
  /** Cash only, as all of these. */
  sales: number;
  refunds: number;
  money_in: number;
  money_out: number;
  expected: number;
  closed_at: string | null;
  counted: number | null;
  /** Less than nothing when cash is missing. */
  difference: number | null;
  reason: string;
  moves: { kind: "in" | "out"; amount: number; reason: string; created_at: string }[];
}

interface CashState {
  open: Drawer | null;
  closed: Drawer[];
  /** Cash since the last closing that went into no drawer. */
  outside: number;
}

type Action = "open" | "in" | "out" | "close";

const WORDS: Record<Action, { title: string; amount: string; button: string; done: string }> = {
  open: { title: "Open the drawer", amount: "Cash in it now (Rs.)", button: "Open", done: "Drawer opened" },
  in: { title: "Put money in", amount: "Amount (Rs.)", button: "Save", done: "Saved" },
  out: { title: "Take money out", amount: "Amount (Rs.)", button: "Save", done: "Saved" },
  close: { title: "Count and close", amount: "Cash you counted (Rs.)", button: "Close the drawer", done: "Drawer closed" },
};

const off = (difference: number) =>
  difference === 0 ? "Matches" : `${formatMoney(Math.abs(difference))} too ${difference > 0 ? "much" : "little"}`;

export default function CashPage() {
  const [state, setState] = useState<CashState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [doing, setDoing] = useState<Action | null>(null);
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [wrong, setWrong] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const { showToast } = useToast();

  const load = useCallback(async () => {
    setError(null);
    try {
      setState(await adminFetch<CashState>("/dashboard/cash"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load the cash drawer. Check your connection and try again.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const drawer = state?.open ?? null;
  const cents = toCents(amount);
  const difference = doing === "close" && drawer && cents !== null ? cents - Math.round(drawer.expected * 100) : 0;

  function begin(action: Action) {
    setDoing(action);
    setAmount("");
    setReason("");
    setWrong(null);
    if (action === "close") load(); // sales may have been made since this page was opened
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!doing) return;
    if (cents === null || (cents === 0 && (doing === "in" || doing === "out"))) return setWrong("Enter an amount, such as 1250 or 1250.50.");
    const money = fromCents(cents);
    const [path, body] =
      doing === "open" ? ["open", { opening: money }]
      : doing === "close" ? ["close", { drawer_id: drawer?.id, counted: money, reason }]
      : ["moves", { kind: doing, amount: money, reason }];
    setSaving(true);
    setWrong(null);
    try {
      await adminFetch(`/dashboard/cash/${path}`, { method: "POST", body: JSON.stringify(body) });
      setDoing(null);
      showToast(WORDS[doing].done, "success");
    } catch (err) {
      setWrong(err instanceof Error ? err.message : "Couldn't save. Try again.");
    } finally {
      setSaving(false);
      await load();
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Money"
        title="Cash drawer"
        description="Open it in the morning, count it when you close. Cash sales and refunds are added for you."
        actions={
          state && (drawer ? (
            <>
              <Button variant="secondary" onClick={() => begin("in")}>Put money in</Button>
              <Button variant="secondary" onClick={() => begin("out")}>Take money out</Button>
              <Button onClick={() => begin("close")}>Count and close</Button>
            </>
          ) : <Button onClick={() => begin("open")}>Open the drawer</Button>)
        }
      />
      {error && <ErrorState message={error} onRetry={load} />}
      {!state && !error && <Skeleton className="h-72 rounded-lg" />}
      {state && !drawer && state.outside !== 0 && (
        <p className="rounded-sm border border-line bg-card px-4 py-3 text-sm text-ink">
          {state.outside > 0 ? `${formatMoney(state.outside)} in cash was taken` : `${formatMoney(-state.outside)} in cash was given back`} since the drawer was closed. It is in no day&rsquo;s count, so include it when you open the drawer.
        </p>
      )}
      {drawer && (
        <section aria-label="Open now" className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard label="Should be in the drawer" value={formatMoney(drawer.expected)} tone="forest" detail={`Open since ${formatWhen(drawer.opened_at)}`} />
            <StatCard label="Cash sales" value={formatMoney(drawer.sales)} detail={drawer.refunds > 0 ? `${formatMoney(drawer.refunds)} given back` : undefined} />
            <StatCard label="At opening" value={formatMoney(drawer.opening)} />
          </div>
          {drawer.moves.length > 0 && <Moves moves={drawer.moves} />}
        </section>
      )}
      {state && !drawer && state.closed.length === 0 && (
        <EmptyState icon={Banknote} title="The drawer is closed" description="Open it with the cash you start the day with. You can take payments without it, but they won't be counted." />
      )}
      {state && state.closed.length > 0 && (
        <section aria-labelledby="closed-days" className="space-y-3">
          <h2 id="closed-days" className="font-serif text-2xl font-semibold text-ink">Closed</h2>
          <ul className="divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs">
            {state.closed.map((day) => (
              <li key={day.id}>
                <details className="px-5 py-3.5 text-sm">
                  <summary className="flex cursor-pointer flex-wrap items-center justify-between gap-x-6 gap-y-1">
                    <span className="min-w-0">
                      <span className="block font-semibold text-ink">{day.closed_at && formatWhen(day.closed_at)}</span>
                      <span className="block break-words text-taupe">{off(day.difference ?? 0)}{day.reason && `: ${day.reason}`}</span>
                    </span>
                    <span className="font-semibold tabular text-ink">{formatMoney(day.counted ?? 0)}</span>
                  </summary>
                  <dl className="mt-3 grid grid-cols-[1fr_auto] gap-x-6 gap-y-1 border-t border-hairline pt-3 text-taupe">
                    {([["At opening", day.opening], ["Cash sales", day.sales], ["Given back", -day.refunds], ["Put in", day.money_in], ["Taken out", -day.money_out], ["Expected", day.expected], ["Counted", day.counted ?? 0]] as const).map(([label, value]) => (
                      <div key={label} className="contents"><dt>{label}</dt><dd className="text-right tabular text-ink">{value < 0 ? `− ${formatMoney(-value)}` : formatMoney(value)}</dd></div>
                    ))}
                  </dl>
                  {day.moves.length > 0 && <div className="mt-3"><Moves moves={day.moves} /></div>}
                </details>
              </li>
            ))}
          </ul>
        </section>
      )}
      {doing && (
        <Modal
          open
          size="sm"
          onClose={() => setDoing(null)}
          title={WORDS[doing].title}
          footer={
            <>
              <Button variant="ghost" onClick={() => setDoing(null)} disabled={saving}>Back</Button>
              <Button type="submit" form="cash-form" loading={saving}>{WORDS[doing].button}</Button>
            </>
          }
        >
          <form id="cash-form" className="space-y-4" onSubmit={submit}>
            {wrong && <p className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{wrong}</p>}
            {doing === "close" && drawer && <p className="text-sm text-taupe">There should be {formatMoney(drawer.expected)}. A closed day can&rsquo;t be changed.</p>}
            <Field label={WORDS[doing].amount} htmlFor="cash-amount"><Input id="cash-amount" inputMode="decimal" required value={amount} onChange={(e) => setAmount(e.target.value)} /></Field>
            {doing === "close" && amount && cents !== null && <p className="text-sm font-medium text-ink" aria-live="polite">{off(difference / 100)}</p>}
            {(doing === "in" || doing === "out" || difference !== 0) && (
              <Field label={doing === "close" ? "Why it differs" : "What for"} htmlFor="cash-reason"><Input id="cash-reason" required maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
            )}
          </form>
        </Modal>
      )}
    </div>
  );
}

function Moves({ moves }: { moves: Drawer["moves"] }) {
  return (
    <ul aria-label="Money put in and taken out" className="divide-y divide-hairline rounded-lg border border-line/80 bg-card text-sm shadow-xs">
      {moves.map((move) => (
        <li key={move.created_at} className="flex justify-between gap-6 px-5 py-3">
          <span className="min-w-0 break-words text-ink">{move.reason} <span className="text-taupe">{formatTime(move.created_at)}</span></span>
          <span className="shrink-0 tabular text-ink">{move.kind === "out" && "− "}{formatMoney(move.amount)}</span>
        </li>
      ))}
    </ul>
  );
}
