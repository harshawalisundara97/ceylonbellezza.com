"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Contact, FileUp } from "lucide-react";
import { ClientItem, ClientSort, fetchClients } from "@/lib/clientRecords";
import { formatDate } from "@/lib/salonTime";
import { PageHeader } from "@/components/ui/PageHeading";
import SearchInput from "@/components/ui/SearchInput";
import SegmentedControl from "@/components/ui/SegmentedControl";
import { useAdminSalon } from "@/components/admin/AdminSalonContext";
import ImportModal from "@/components/admin/ImportModal";
import Avatar from "@/components/ui/Avatar";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import { cn } from "@/components/ui/cn";
import ClientDetailPanel from "./ClientDetailPanel";

const shortDate = (when: string) => formatDate(when, { day: "numeric", month: "short", year: "numeric" });

export default function ClientsPage() {
  const [clients, setClients] = useState<ClientItem[] | null>(null);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<ClientSort>("recent");
  const [activeId, setActiveId] = useState<string | null>(null);
  const [importing, setImporting] = useState(false);
  const { salon } = useAdminSalon();
  const [loadingMore, setLoadingMore] = useState(false);
  const latest = useRef(0);
  const detailRef = useRef<HTMLDivElement>(null);

  const load = useCallback(
    async (skip = 0) => {
      const request = ++latest.current;
      setError(null);
      try {
        const page = await fetchClients(query, sort, skip);
        if (request !== latest.current) return; // a newer search is on its way
        setClients((shown) => (skip ? [...(shown ?? []), ...page.clients.filter((c) => !shown?.some((s) => s.id === c.id))] : page.clients));
        setTotal(page.total);
      } catch (err) {
        if (request === latest.current) setError(err instanceof Error ? err.message : "Couldn't load clients. Check your connection and try again.");
      }
    },
    [query, sort]
  );

  useEffect(() => {
    const timer = setTimeout(load, query ? 250 : 0);
    return () => clearTimeout(timer);
  }, [load, query]);

  useEffect(() => {
    setActiveId(new URLSearchParams(window.location.search).get("client"));
  }, []);

  function select(id: string | null) {
    setActiveId(id);
    const url = new URL(window.location.href);
    if (id) url.searchParams.set("client", id);
    else url.searchParams.delete("client");
    window.history.replaceState(null, "", url.toString());
    if (id && window.innerWidth < 1024) requestAnimationFrame(() => detailRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }));
  }

  async function more() {
    setLoadingMore(true);
    await load(clients?.length);
    setLoadingMore(false);
  }

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Appointments" title="Clients" description="Everyone who has booked with you, and those you bring from a spreadsheet. People are recognised by their email address, or by phone number when they gave no email."
        actions={salon && salon.your_role !== "stylist" && <Button variant="secondary" onClick={() => setImporting(true)}><FileUp className="h-4 w-4" aria-hidden /> Import</Button>}
      />
      {importing && <ImportModal kind="clients" onClose={() => setImporting(false)} onSaved={() => { setImporting(false); load(); }} />}
      {error && <ErrorState message={error} onRetry={() => load()} />}
      {!clients && !error && (
        <div className="grid gap-4 lg:grid-cols-[380px_1fr]">
          <Skeleton className="h-[520px] rounded-lg" />
          <Skeleton className="h-[520px] rounded-lg" />
        </div>
      )}
      {clients && !error && clients.length === 0 && !query && (
        <EmptyState icon={Contact} title="No clients yet" description="When someone books, they'll appear here with their booking history." />
      )}
      {clients && !error && (clients.length > 0 || query) && (
        <div className="grid items-start gap-4 lg:grid-cols-[380px_1fr]">
          <section className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs lg:sticky lg:top-20" aria-label="Client list">
            <div className="space-y-3 border-b border-hairline p-4">
              <p className="text-sm font-semibold text-ink" aria-live="polite">{total} {total === 1 ? "client" : "clients"}</p>
              <SearchInput label="Search clients" placeholder="Name, email or phone" value={query} onChange={setQuery} />
              <SegmentedControl<ClientSort>
                label="Sort clients"
                size="sm"
                value={sort}
                onChange={setSort}
                options={[
                  { value: "recent", label: "Recent" },
                  { value: "visits", label: "Most visits" },
                  { value: "name", label: "A–Z" },
                ]}
              />
            </div>
            {clients.length === 0 ? (
              <p className="p-6 text-center text-sm text-taupe">No clients match &ldquo;{query}&rdquo;.</p>
            ) : (
              <div className="max-h-[560px] overflow-y-auto scrollbar-thin">
                <ul className="divide-y divide-hairline">
                  {clients.map((c) => (
                    <li key={c.id}>
                      <button
                        type="button"
                        onClick={() => select(c.id)}
                        aria-current={c.id === activeId || undefined}
                        className={cn("flex w-full items-center gap-3 px-4 py-3 text-left transition-colors", c.id === activeId ? "bg-accent-light/60" : "hover:bg-surface/60")}
                      >
                        <Avatar name={c.name} size="md" />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm font-semibold text-ink">{c.name}</span>
                          <span className="block truncate text-xs text-taupe">
                            {c.next_visit ? `Next visit ${shortDate(c.next_visit)}` : c.last_visit ? `Last visit ${shortDate(c.last_visit)}` : "No visits yet"}
                          </span>
                        </span>
                        {c.visits >= 2 && <Badge variant="champagne">{c.visits} visits</Badge>}
                      </button>
                    </li>
                  ))}
                </ul>
                {clients.length < total && (
                  <div className="p-4"><Button variant="secondary" size="sm" className="w-full" loading={loadingMore} onClick={more}>Show more</Button></div>
                )}
              </div>
            )}
          </section>
          <div ref={detailRef} className="scroll-mt-20">
            {activeId ? (
              <ClientDetailPanel key={activeId} clientId={activeId} onBack={() => select(null)} onChanged={() => load()} />
            ) : (
              <EmptyState icon={Contact} title="Select a client" description="See their contact details, your notes and every booking they've made." className="min-h-[420px] justify-center" />
            )}
          </div>
        </div>
      )}
    </div>
  );
}
