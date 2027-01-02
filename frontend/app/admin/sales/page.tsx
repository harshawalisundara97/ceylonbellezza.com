"use client";

import { useCallback, useEffect, useState } from "react";
import { Download, Plus, ReceiptText } from "lucide-react";
import { formatMoney } from "@/lib/format";
import { formatTime, formatWhen } from "@/lib/salonTime";
import { fetchOwed, fetchSales, methodLabel, MoneyOwed as Owed, Sale, SalesPeriod } from "@/lib/sales";
import { downloadTaxReceipts, fetchTax } from "@/lib/tax";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import StatCard from "@/components/ui/StatCard";
import { useToast } from "@/components/ui/Toast";
import MoneyOwed from "@/components/admin/MoneyOwed";
import PeriodPicker, { lastDays } from "@/components/admin/PeriodPicker";
import ReceiptModal from "@/components/admin/ReceiptModal";
import TakePaymentModal from "@/components/admin/TakePaymentModal";

export default function SalesPage() {
  const [days, setDays] = useState(() => lastDays(1));
  const [period, setPeriod] = useState<SalesPeriod | null>(null);
  const [owed, setOwed] = useState<Owed | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selling, setSelling] = useState(false);
  const [open, setOpen] = useState<Sale | null>(null);
  const [hasTax, setHasTax] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const { showToast } = useToast();

  const load = useCallback(async () => {
    setError(null);
    try {
      const [sales, debts] = await Promise.all([fetchSales(days), fetchOwed()]);
      setPeriod(sales);
      setOwed(debts);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load sales. Check your connection and try again.");
    }
  }, [days]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    fetchTax().then((tax) => setHasTax(tax.entries.length > 0)).catch(() => {}); // only the button is missing then
  }, []);

  async function downloadTax() {
    setDownloading(true);
    try {
      await downloadTaxReceipts(days);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Couldn't make the file. Try again.", "error");
    } finally {
      setDownloading(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Money"
        title="Sales"
        description="What you recorded as paid. To take a payment for a booking, open it and choose Take payment."
        actions={
          <>
            {hasTax && <Button variant="secondary" loading={downloading} onClick={downloadTax}><Download className="h-4 w-4" aria-hidden /> Tax on these days</Button>}
            <Button onClick={() => setSelling(true)}><Plus className="h-4 w-4" aria-hidden /> New sale</Button>
          </>
        }
      />
      {owed && owed.sales.length > 0 && !error && <MoneyOwed owed={owed} onOpen={setOpen} />}
      <PeriodPicker value={days} onChange={setDays} />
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
                      <span className="block text-taupe">Receipt {sale.number}, {days.from === days.to ? formatTime(sale.created_at) : formatWhen(sale.created_at)}, {sale.lines.map((item) => item.name).join(", ")}</span>
                    </span>
                    <span className="flex items-center gap-3">
                      {sale.owed > 0 && <Badge variant="neutral">{formatMoney(sale.owed)} owed</Badge>}
                      {(sale.refunded > 0 || sale.cancelled) && <Badge variant="neutral">{!sale.cancelled ? "Partly refunded" : sale.paid > 0 ? "Refunded" : "Undone"}</Badge>}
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
