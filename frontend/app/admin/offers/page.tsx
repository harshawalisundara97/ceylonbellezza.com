"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { BadgePercent, Plus } from "lucide-react";
import { adminFetch } from "@/lib/adminApi";
import { formatMoney } from "@/lib/format";
import { archivePackage, archivePromotion, createPackage, createPromotion, fetchPackages, fetchPromotions, longDay, Package, Promotion, takesOff } from "@/lib/offers";
import { fromCents, toCents } from "@/lib/sales";
import { toIsoDate } from "@/lib/salonTime";
import type { Service } from "@/lib/types";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import Dropdown from "@/components/ui/Dropdown";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";

const EMPTY = { name: "", kind: "percent", off: "", service: "", first: "", last: "", limit: "", once: false, visits: "5", price: "", days: "180" };
const STATE = { active: "Running", coming: "Starts later", over: "Over", used_up: "All used", ended: "Ended" } as const;

export default function OffersPage() {
  const [promotions, setPromotions] = useState<Promotion[] | null>(null);
  const [packages, setPackages] = useState<Package[]>([]);
  const [services, setServices] = useState<(Service & { archived: boolean })[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [adding, setAdding] = useState<"promotion" | "package" | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const { showToast } = useToast();

  const load = useCallback(async () => {
    setError(null);
    try {
      const [running, sold, all] = await Promise.all([fetchPromotions(), fetchPackages(), adminFetch<(Service & { archived: boolean })[]>("/dashboard/services")]);
      setPackages(sold);
      setServices(all.filter((service) => !service.archived));
      setPromotions(running);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load your offers. Check your connection and try again.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function run(action: () => Promise<void>, done: string) {
    setBusy(true);
    try {
      await action();
      setAdding(null);
      showToast(done, "success");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Couldn't save. Try again.", "error");
    } finally {
      setBusy(false);
    }
  }

  function open(kind: "promotion" | "package") {
    const today = toIsoDate(new Date());
    setForm({ ...EMPTY, first: today, last: today, service: kind === "package" ? services[0]?.id ?? "" : "" });
    setAdding(kind);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const cents = toCents(adding === "package" ? form.price : form.off);
    if (adding === "package") {
      if (!cents) return showToast("Enter a price, such as 8000.", "error");
      const offer = { name: form.name, service_id: form.service, visits: Number(form.visits), price: fromCents(cents), valid_days: Number(form.days) };
      return run(async () => setPackages(await createPackage(offer)), `${form.name} added`);
    }
    const percent = form.kind === "percent";
    if (!cents || (percent && (cents % 100 !== 0 || cents > 10000))) return showToast(percent ? "Enter a whole percentage up to 100." : "Enter an amount, such as 500.", "error");
    run(
      async () =>
        setPromotions(
          await createPromotion({
            name: form.name, percent: percent ? cents / 100 : null, amount: percent ? null : fromCents(cents), service_id: form.service || null,
            first_day: form.first, last_day: form.last, use_limit: form.limit ? Number(form.limit) : null, once_per_client: form.once,
          })
        ),
      `${form.name} added`
    );
  }

  const set = (key: keyof typeof EMPTY) => (event: { target: { value: string } }) => setForm({ ...form, [key]: event.target.value });
  const row = "flex flex-wrap items-center gap-x-6 gap-y-2 px-5 py-4";
  const list = "divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs";

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Money" title="Promotions and packages" description="Clients see them on your public page. You take them off when the client pays." />
      {error && <ErrorState message={error} onRetry={load} />}
      {!promotions && !error && <Skeleton className="h-72 rounded-lg" />}
      {promotions && (
        <>
          <section className="space-y-3" aria-labelledby="promotions">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="promotions" className="font-serif text-2xl font-semibold text-ink">Promotions</h2>
              <Button onClick={() => open("promotion")}><Plus className="h-4 w-4" aria-hidden /> Add promotion</Button>
            </div>
            {promotions.length === 0 && <EmptyState icon={BadgePercent} title="No promotions yet" description="Take a percentage or an amount off visits on the days you choose." compact />}
            {promotions.length > 0 && (
              <ul className={list}>
                {promotions.map((p) => (
                  <li key={p.id} className={row}>
                    <div className="min-w-0 flex-1 basis-60">
                      <p className="break-words font-medium text-ink">{p.name} <Badge variant={p.state === "active" ? "success" : "neutral"}>{STATE[p.state]}</Badge></p>
                      <p className="text-[13px] text-taupe">
                        {takesOff(p)} {p.service_name ?? "every service"}, {p.first_day === p.last_day ? longDay(p.last_day) : `${longDay(p.first_day)} to ${longDay(p.last_day)}`}{p.once_per_client && ", once for each client"}
                      </p>
                    </div>
                    <p className="text-sm tabular text-ink">Used {p.used}{p.use_limit !== null && ` of ${p.use_limit}`}</p>
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={busy}
                      aria-label={`${p.archived ? "Restore" : "End"} ${p.name}`}
                      onClick={() => run(async () => setPromotions(await archivePromotion(p.id, !p.archived)), p.archived ? `${p.name} is back` : `${p.name} ended`)}
                    >
                      {p.archived ? "Restore" : "End"}
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <section className="space-y-3" aria-labelledby="packages">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 id="packages" className="font-serif text-2xl font-semibold text-ink">Packages</h2>
              <Button onClick={() => open("package")} disabled={services.length === 0}><Plus className="h-4 w-4" aria-hidden /> Add package</Button>
            </div>
            <p className="text-sm text-taupe">Several visits paid at once. Sell one from the client&rsquo;s page.</p>
            {packages.length > 0 && (
              <ul className={list}>
                {packages.map((p) => (
                  <li key={p.id} className={row}>
                    <div className="min-w-0 flex-1 basis-60">
                      <p className="break-words font-medium text-ink">{p.name} {p.archived && <Badge variant="neutral">Not for sale</Badge>}</p>
                      <p className="text-[13px] text-taupe">{p.visits} visits for {p.service_name}, to use within {p.valid_days} days</p>
                    </div>
                    <p className="text-sm tabular text-ink">{formatMoney(p.price)}</p>
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={busy}
                      aria-label={`${p.archived ? "Sell again:" : "Stop selling"} ${p.name}`}
                      onClick={() => run(async () => setPackages(await archivePackage(p.id, !p.archived)), p.archived ? `${p.name} is for sale` : `${p.name} is no longer for sale`)}
                    >
                      {p.archived ? "Sell again" : "Stop selling"}
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </>
      )}
      {adding && (
        <Modal
          open
          size="sm"
          onClose={() => setAdding(null)}
          title={adding === "package" ? "Add package" : "Add promotion"}
          description="This can't be changed later. You can stop it and add another."
          footer={
            <>
              <Button variant="ghost" onClick={() => setAdding(null)} disabled={busy}>Back</Button>
              <Button type="submit" form="offer-form" loading={busy}>Save</Button>
            </>
          }
        >
          <form id="offer-form" className="space-y-4" onSubmit={submit}>
            <Field label="Name" htmlFor="offer-name" hint="Clients see it on your page and on the receipt."><Input id="offer-name" required maxLength={100} value={form.name} onChange={set("name")} /></Field>
            <Field label="Service" htmlFor="offer-service">
              <Dropdown id="offer-service" value={form.service} onChange={set("service")}>
                {adding === "promotion" && <option value="">Every service</option>}
                {services.map((service) => <option key={service.id} value={service.id}>{service.name}, {service.options.length > 0 && "from "}{formatMoney(service.price)}</option>)}
              </Dropdown>
            </Field>
            {adding === "package" ? (
              <>
                <Field label="Visits" htmlFor="offer-visits"><Input id="offer-visits" type="number" min={2} max={100} step={1} required value={form.visits} onChange={set("visits")} /></Field>
                <Field label="Price for all of them (Rs.)" htmlFor="offer-price"><Input id="offer-price" inputMode="decimal" required value={form.price} onChange={set("price")} /></Field>
                <Field label="Days to use them" htmlFor="offer-days" hint="Counted from the day it is sold."><Input id="offer-days" type="number" min={1} max={1095} step={1} required value={form.days} onChange={set("days")} /></Field>
              </>
            ) : (
              <>
                <Field label="Takes off" htmlFor="offer-off">
                  <div className="grid grid-cols-[1fr_5rem] gap-2">
                    <Input id="offer-off" inputMode="decimal" required value={form.off} onChange={set("off")} />
                    <Dropdown aria-label="Takes off in" value={form.kind} onChange={set("kind")}>
                      <option value="percent">%</option>
                      <option value="amount">Rs.</option>
                    </Dropdown>
                  </div>
                </Field>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label="First day" htmlFor="offer-first"><Input id="offer-first" type="date" required value={form.first} onChange={set("first")} /></Field>
                  <Field label="Last day" htmlFor="offer-last"><Input id="offer-last" type="date" required min={form.first} value={form.last} onChange={set("last")} /></Field>
                </div>
                <Field label="How many times in all" htmlFor="offer-limit" optional><Input id="offer-limit" type="number" min={1} max={100000} step={1} value={form.limit} onChange={set("limit")} /></Field>
                <label className="flex items-center gap-2.5 text-sm text-ink">
                  <input type="checkbox" className="h-4 w-4 accent-accent" checked={form.once} onChange={(e) => setForm({ ...form, once: e.target.checked })} /> Once for each client
                </label>
              </>
            )}
          </form>
        </Modal>
      )}
    </div>
  );
}
