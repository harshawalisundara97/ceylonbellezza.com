"use client";

import { useCallback, useEffect, useState } from "react";
import { formatMoney } from "@/lib/format";
import { platformFetch, PlatformApiError } from "@/lib/platformApi";
import PeriodPicker, { lastDays, periodQuery } from "@/components/admin/PeriodPicker";
import Badge from "@/components/ui/Badge";
import ErrorState from "@/components/ui/ErrorState";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import StatCard from "@/components/ui/StatCard";

interface Totals {
  booked: number;
  completed: number;
  no_shows: number;
  value: number;
  salons_with_bookings: number;
  new_salons: number;
}

interface MarketplaceReport {
  active_salons: number;
  suspended_salons: number;
  now: Totals;
  before: Totals;
  salons: { id: string; name: string; city: string; status: string; booked: number; completed: number; no_shows: number; value: number }[];
}

/** The change since the same number of days before, in words. */
function change(now: number, before: number): string {
  if (now === before) return "Same as the days before";
  if (before === 0) return "None in the days before";
  const percent = Math.round((Math.abs(now - before) / before) * 100);
  return `${percent < 1 ? "Under 1" : percent}% ${now > before ? "more" : "less"} than the days before`;
}

export default function MarketplaceReportPage() {
  const [days, setDays] = useState(() => lastDays(30));
  const [report, setReport] = useState<MarketplaceReport | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setReport(await platformFetch<MarketplaceReport>(`/admin/reports?${periodQuery(days)}`));
    } catch (err) {
      setError(err instanceof PlatformApiError ? err.message : "Couldn't load the report. Check your connection and try again.");
    }
  }, [days]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Marketplace"
        title="Reports"
        description="Bookings count on the day of the appointment. Each number is compared with as many days right before."
      />
      <PeriodPicker value={days} onChange={setDays} />
      {error && <ErrorState message={error} onRetry={load} />}
      {!report && !error && <Skeleton className="h-96 rounded-lg" />}
      {report && !error && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard tone="forest" label="Bookings" value={report.now.booked} detail={change(report.now.booked, report.before.booked)} />
            <StatCard
              label="Completed value"
              value={<span className="text-[2rem]">{formatMoney(report.now.value)}</span>}
              detail={change(report.now.value, report.before.value)}
            />
            <StatCard
              label="Salons with bookings"
              value={report.now.salons_with_bookings}
              detail={`${report.before.salons_with_bookings} in the days before. ${report.active_salons} live now, ${report.suspended_salons} suspended`}
            />
            <StatCard label="New salons" value={report.now.new_salons} detail={`${report.before.new_salons} in the days before`} />
          </div>
          <section className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
            <h2 className="border-b border-hairline px-5 py-3 font-serif text-xl font-semibold text-ink">By salon</h2>
            <div className="overflow-x-auto" tabIndex={0} role="group" aria-label="By salon, table">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-right text-xs text-taupe">
                    <th scope="col" className="px-5 py-2 text-left font-medium">Salon</th>
                    <th scope="col" className="px-3 py-2 font-medium">Booked</th>
                    <th scope="col" className="px-3 py-2 font-medium">Completed</th>
                    <th scope="col" className="px-3 py-2 font-medium">No-shows</th>
                    <th scope="col" className="px-5 py-2 font-medium">Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline border-t border-hairline">
                  {report.salons.map((salon) => (
                    <tr key={salon.id} className="text-right tabular text-ink">
                      <th scope="row" className="px-5 py-2.5 text-left font-medium">
                        {salon.name} <span className="font-normal text-taupe">{salon.city}</span>
                        {salon.status !== "active" && <Badge variant="danger" className="ml-2">Suspended</Badge>}
                      </th>
                      <td className="px-3 py-2.5">{salon.booked}</td>
                      <td className="px-3 py-2.5">{salon.completed}</td>
                      <td className="px-3 py-2.5">{salon.no_shows}</td>
                      <td className="whitespace-nowrap px-5 py-2.5">{formatMoney(salon.value)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
