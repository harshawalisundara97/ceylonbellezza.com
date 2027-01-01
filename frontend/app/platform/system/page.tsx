"use client";

import { useCallback, useEffect, useState } from "react";
import { platformFetch, PlatformApiError } from "@/lib/platformApi";
import { formatWhen } from "@/lib/salonTime";
import Badge from "@/components/ui/Badge";
import ErrorState from "@/components/ui/ErrorState";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";

interface SystemState {
  jobs: { name: string; label: string; state: keyof typeof STATES; last_good_at: string | null; last_failed_at: string | null }[];
  emails: { waiting: number; given_up: number };
}

const STATES = {
  ok: { label: "Working", variant: "success" },
  late: { label: "Stopped", variant: "danger" },
  failed: { label: "Last run failed", variant: "danger" },
  never: { label: "Not run yet", variant: "neutral" },
  off: { label: "Not set up", variant: "neutral" },
} as const;

export default function PlatformSystemPage() {
  const [system, setSystem] = useState<SystemState | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setSystem(await platformFetch<SystemState>("/admin/system"));
    } catch (err) {
      setError(err instanceof PlatformApiError ? err.message : "Couldn't load this page. Check your connection and try again.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Marketplace" title="System" description="Work that runs by itself. You get an email when it stops, if an address for alerts is set." />
      {error && <ErrorState message={error} onRetry={load} />}
      {!system && !error && <Skeleton className="h-48 rounded-lg" />}
      {system && (
        <>
          <section className="rounded-lg border border-line/80 bg-card shadow-xs">
            <h2 className="border-b border-hairline px-5 py-4 font-serif text-2xl font-semibold text-ink">Scheduled work</h2>
            <ul className="divide-y divide-hairline">
              {system.jobs.map((job) => (
                <li key={job.name} className="flex flex-wrap items-center gap-3 px-5 py-4 text-sm">
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-ink">{job.label}</p>
                    <p className="text-taupe">Last good run: {job.last_good_at ? formatWhen(job.last_good_at) : "none yet"}</p>
                    {job.last_failed_at && <p className="text-taupe">Last failure: {formatWhen(job.last_failed_at)}</p>}
                  </div>
                  <Badge variant={STATES[job.state].variant}>{STATES[job.state].label}</Badge>
                </li>
              ))}
            </ul>
          </section>
          <section className="rounded-lg border border-line/80 bg-card p-5 text-sm shadow-xs">
            <h2 className="font-serif text-2xl font-semibold text-ink">Emails</h2>
            <p className="mt-2 text-ink">{system.emails.waiting} waiting to be sent or tried again</p>
            <p className="text-ink">{system.emails.given_up} could not be sent in the last 7 days</p>
          </section>
        </>
      )}
    </div>
  );
}
