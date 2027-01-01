"use client";

import { useCallback, useEffect, useState } from "react";
import { ChartColumn, Download } from "lucide-react";
import { BOOKING_STATUSES } from "@/lib/adminData";
import { downloadBookings, fetchReport, Report, ReportRow } from "@/lib/reports";
import { formatMoney } from "@/lib/format";
import { fromIsoDate, isSameDay, startOfDay } from "@/lib/salonTime";
import BookingsChart from "@/components/admin/BookingsChart";
import PeriodPicker, { thisMonth } from "@/components/admin/PeriodPicker";
import Button from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import StatCard from "@/components/ui/StatCard";
import StatusBadge from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/Toast";

/** More bars than this are too thin to read. */
const CHART_DAYS = 31;

function percent(part: number, whole: number) {
  return whole === 0 ? "–" : `${Math.round((part / whole) * 100)}%`;
}

function Breakdown({ title, of, rows }: { title: string; of: string; rows: ReportRow[] }) {
  return (
    <section className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
      <h2 className="border-b border-hairline px-5 py-3 font-serif text-xl font-semibold text-ink">{title}</h2>
      <div className="overflow-x-auto" tabIndex={0} role="group" aria-label={`${title}, table`}>
        <table className="w-full text-sm">
          <thead>
            <tr className="text-right text-xs text-taupe">
              <th scope="col" className="px-5 py-2 text-left font-medium">{of}</th>
              <th scope="col" className="px-3 py-2 font-medium">Booked</th>
              <th scope="col" className="px-3 py-2 font-medium">Completed</th>
              <th scope="col" className="px-3 py-2 font-medium">No-shows</th>
              <th scope="col" className="px-5 py-2 font-medium">Value</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline border-t border-hairline">
            {rows.map((row) => (
              <tr key={row.id ?? "none"} className="text-right tabular text-ink">
                <th scope="row" className="px-5 py-2.5 text-left font-medium">{row.name}</th>
                <td className="px-3 py-2.5">{row.booked}</td>
                <td className="px-3 py-2.5">{row.completed}</td>
                <td className="px-3 py-2.5">{row.no_shows}</td>
                <td className="whitespace-nowrap px-5 py-2.5">{formatMoney(row.value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

export default function ReportsPage() {
  const [days, setDays] = useState(thisMonth);
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const { showToast } = useToast();

  const load = useCallback(async () => {
    setError(null);
    try {
      setReport(await fetchReport(days));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load the report. Check your connection and try again.");
    }
  }, [days]);

  useEffect(() => {
    load();
  }, [load]);

  async function save() {
    setSaving(true);
    try {
      await downloadBookings(days);
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Couldn't make the file. Try again.", "error");
    } finally {
      setSaving(false);
    }
  }

  const total = report ? BOOKING_STATUSES.reduce((sum, status) => sum + report.statuses[status], 0) : 0;
  const today = startOfDay(new Date());
  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Money"
        title="Reports"
        description="Bookings count on the day of the appointment, payments on the day you took them."
        actions={<Button variant="secondary" loading={saving} onClick={save}><Download className="h-4 w-4" aria-hidden /> Bookings as a spreadsheet</Button>}
      />
      <PeriodPicker value={days} onChange={setDays} />
      {error && <ErrorState message={error} onRetry={load} />}
      {!report && !error && <Skeleton className="h-96 rounded-lg" />}
      {report && !error && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard tone="forest" label="Money kept" value={<span className="text-[2rem]">{formatMoney(report.taken - report.refunded)}</span>} detail={report.refunded > 0 ? `${formatMoney(report.refunded)} refunded` : "Payments you recorded"} />
            <StatCard label="Completed visits" value={report.statuses.completed} detail={`Worth ${formatMoney(report.value)} before discounts${report.walk_ins > 0 ? `, ${report.walk_ins} without a booking` : ""}`} />
            <StatCard label="Clients who came" value={report.clients} detail={`${report.new_clients} for the first time`} />
            <StatCard label="No-shows" value={percent(report.statuses.no_show, report.statuses.no_show + report.statuses.completed - report.walk_ins)} detail={`${report.statuses.no_show} did not come`} />
          </div>
          {total === 0 ? (
            <EmptyState icon={ChartColumn} title="No bookings in these days" description="Choose other days to see how they went." />
          ) : (
            <>
              <Card>
                <CardHeader title="All bookings" />
                <ul className="mt-4 flex flex-wrap gap-x-6 gap-y-3 text-sm">
                  {BOOKING_STATUSES.map((status) => (
                    <li key={status} className="flex items-center gap-2"><StatusBadge status={status} /> <span className="font-semibold tabular text-ink">{report.statuses[status]}</span></li>
                  ))}
                </ul>
                {report.days.length > 1 && report.days.length <= CHART_DAYS && (
                  <div className="mt-6">
                    <BookingsChart
                      days={report.days.map(({ day, booked }) => {
                        const date = fromIsoDate(day);
                        return { date, count: booked, future: date > today, today: isSameDay(date, today) };
                      })}
                    />
                  </div>
                )}
              </Card>
              <div className="grid items-start gap-4 xl:grid-cols-2">
                <Breakdown title="By service" of="Service" rows={report.services} />
                <Breakdown title="By stylist" of="Stylist" rows={report.staff} />
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
