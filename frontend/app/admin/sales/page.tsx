"use client";

import { useCallback, useEffect, useState } from "react";
import { Plus, ReceiptText } from "lucide-react";
import { formatMoney } from "@/lib/format";
import { addDays, formatTime, formatWhen, fromIsoDate, startOfDay, toIsoDate } from "@/lib/salonTime";
import { fetchSales, methodLabel, Sale, SalesPeriod } from "@/lib/sales";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import StatCard from "@/components/ui/StatCard";
import ReceiptModal from "@/components/admin/ReceiptModal";
import TakePaymentModal from "@/components/admin/TakePaymentModal";

const today = () => toIsoDate(startOfDay(new Date()));

export default function SalesPage() {
  const [from, setFrom] = useState(today);
  const [to, setTo] = useState(today);
  const [period, setPeriod] = useState<SalesPeriod | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selling, setSelling] = useState(false);
  const [open, setOpen] = useState<Sale | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setPeriod(await fetchSales(fromIsoDate(from), fromIsoDate(to)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load sales. Check your connection and try again.");
    }
  }, [from, to]);

  useEffect(() => {
    load();
  }, [load]);

  const show = (days: number) => {
    setFrom(toIsoDate(addDays(new Date(), 1 - days)));
    setTo(today());
  };

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Money"
        title="Sales"
        description="What you recorded as paid. To take a payment, open the booking and choose Take payment."
        actions={<Button onClick={() => setSelling(true)}><Plus className="h-4 w-4" aria-hidden /> Sell products</Button>}
      />
      <div className="flex flex-wrap items-end gap-3">
        <Field label="From" htmlFor="sales-from"><Input id="sales-from" type="date" value={from} max={to} onChange={(e) => e.target.value && setFrom(e.target.value)} /></Field>
        <Field label="To" htmlFor="sales-to"><Input id="sales-to" type="date" value={to} min={from} onChange={(e) => e.target.value && setTo(e.target.value)} /></Field>
        <Button variant="ghost" onClick={() => show(1)}>Today</Button>
        <Button variant="ghost" onClick={() => show(7)}>Last 7 days</Button>
        <Button variant="ghost" onClick={() => show(30)}>Last 30 days</Button>
      </div>
      {error && <ErrorState message={error} onRetry={load} />}
      {!period && !error && <Skeleton className="h-72 rounded-lg" />}
      {period && !error && (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard label="Kept" value={formatMoney(period.taken - period.refunded)} tone="forest" detail="Taken less refunds" />
            <StatCard label="Taken" value={formatMoney(period.taken)} />
            <StatCard label="Refunded" value={formatMoney(period.refunded)} detail="Counted on the day it was given back" />
          </div>
          {period.methods.length > 0 && (
            <ul className="flex flex-wrap gap-x-8 gap-y-2 rounded-lg border border-line/80 bg-card px-5 py-4 text-sm shadow-xs" aria-label="By way of paying">
              {period.methods.map((m) => (
                <li key={m.method}><span className="text-taupe">{methodLabel(m.method)}</span> <span className="font-semibold tabular text-ink">{formatMoney(m.taken - m.refunded)}</span></li>
              ))}
            </ul>
          )}
          {period.sales.length === 0 ? (
            <EmptyState icon={ReceiptText} title="No sales in these days" description="Payments you record on bookings appear here." />
          ) : (
            <ul className="divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs">
              {period.sales.map((sale) => (
                <li key={sale.id}>
                  <button type="button" onClick={() => setOpen(sale)} className="flex w-full flex-wrap items-center justify-between gap-x-6 gap-y-1 px-5 py-3.5 text-left text-sm hover:bg-surface/50">
                    <span className="min-w-0">
                      <span className="block font-semibold text-ink">{sale.customer_name || "Walk-in"}</span>
                      <span className="block text-taupe">Receipt {sale.number}, {from === to ? formatTime(sale.created_at) : formatWhen(sale.created_at)}, {sale.lines.map((item) => item.name).join(", ")}</span>
                    </span>
                    <span className="flex items-center gap-3">
                      {sale.refunded > 0 && <Badge variant="neutral">{sale.refunded === sale.total ? "Refunded" : "Partly refunded"}</Badge>}
                      <span className="font-semibold tabular text-ink">{formatMoney(sale.total)}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
      {selling && <TakePaymentModal onClose={() => setSelling(false)} onPaid={(sale) => { setSelling(false); setOpen(sale); load(); }} />}
      {open && <ReceiptModal sale={open} onClose={() => setOpen(null)} onChanged={(sale) => { setOpen(sale); load(); }} />}
    </div>
  );
}
