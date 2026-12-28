"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { CalendarCheck2, Check, Clock3, Scissors, UserRound, Wallet } from "lucide-react";
import { BookingError, createBooking, getFreeTimes } from "@/lib/api";
import { CreatedBooking, SalonDetail } from "@/lib/types";
import { formatWhen } from "@/lib/salonTime";
import { formatCurrency } from "@/lib/format";
import { useToast } from "@/components/ui/Toast";
import Input from "@/components/ui/Input";
import Field from "@/components/ui/Field";
import Button from "@/components/ui/Button";
import Avatar from "@/components/ui/Avatar";
import { cn } from "@/components/ui/cn";
import { SELECT_SERVICE_EVENT } from "./BookServiceButton";
import TimePicker from "./TimePicker";

type Gender = "" | "male" | "female" | "other" | "child";

const EMPTY_FORM = {
  service_id: "",
  staff_id: "",
  scheduled_at: "",
  customer_name: "",
  customer_phone: "",
  customer_email: "",
  gender: "" as Gender,
};

const GENDER_OPTIONS: { value: Exclude<Gender, "">; label: string }[] = [
  { value: "female", label: "Woman" },
  { value: "male", label: "Man" },
  { value: "child", label: "Child" },
  { value: "other", label: "Other" },
];

function StepTitle({ n, title, done }: { n: number; title: string; done: boolean }) {
  return (
    <h3 className="flex items-center gap-3 text-[15px] font-semibold text-ink">
      <span
        className={cn(
          "flex h-7 w-7 items-center justify-center rounded-full text-xs font-semibold transition-colors",
          done ? "bg-accent text-white" : "bg-surface text-taupe ring-1 ring-line"
        )}
        aria-hidden
      >
        {done ? <Check className="h-3.5 w-3.5" /> : n}
      </span>
      {title}
    </h3>
  );
}

export default function BookingForm({ salon }: { salon: SalonDetail }) {
  const { showToast } = useToast();
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState<string | null>(null);
  const [confirmed, setConfirmed] = useState<CreatedBooking | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [reload, setReload] = useState(0);

  const loadTimes = useCallback(
    (from: string, days: number) =>
      getFreeTimes(salon.slug, { serviceId: form.service_id, staffId: form.staff_id, from, days }),
    [salon.slug, form.service_id, form.staff_id]
  );

  /** The free times depend on the service and stylist, so changing either clears the time. */
  function chooseService(id: string) {
    setForm((f) => {
      const stillOffered = salon.staff.some((s) => s.id === f.staff_id && s.service_ids.includes(id));
      return { ...f, service_id: id, staff_id: stillOffered ? f.staff_id : "", scheduled_at: "" };
    });
  }

  useEffect(() => {
    function onSelect(event: Event) {
      const id = (event as CustomEvent<string>).detail;
      setConfirmed(null);
      chooseService(id);
    }
    window.addEventListener(SELECT_SERVICE_EVENT, onSelect);
    return () => window.removeEventListener(SELECT_SERVICE_EVENT, onSelect);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [salon]);

  const service = salon.services.find((s) => s.id === form.service_id) ?? null;
  const staff = salon.staff.find((s) => s.id === form.staff_id) ?? null;
  const team = service ? salon.staff.filter((s) => s.service_ids.includes(service.id)) : [];

  const grouped = useMemo(() => {
    const groups = new Map<string, typeof salon.services>();
    for (const s of salon.services) groups.set(s.category, [...(groups.get(s.category) ?? []), s]);
    return Array.from(groups.entries());
  }, [salon]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (!service) return setError("Choose a service to book.");
    if (!form.scheduled_at) return setError("Choose a time.");
    if (!form.gender) return setError("Tell us who the appointment is for.");
    setSubmitting(true);
    try {
      const booking = await createBooking(salon.slug, {
        service_id: form.service_id,
        staff_id: form.staff_id || null,
        scheduled_at: form.scheduled_at,
        customer_name: form.customer_name,
        customer_phone: form.customer_phone,
        customer_email: form.customer_email,
        gender: form.gender as Exclude<Gender, "">,
      });
      setConfirmed(booking);
      setForm(EMPTY_FORM);
      showToast("Booking request sent", "success");
      document.getElementById("book")?.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      const message = err instanceof Error ? err.message : "Booking failed";
      setError(message);
      if (err instanceof BookingError && err.taken) {
        setForm((f) => ({ ...f, scheduled_at: "" }));
        setReload((n) => n + 1);
      }
      showToast(message, "error");
    } finally {
      setSubmitting(false);
    }
  }

  if (salon.services.length === 0) {
    return (
      <section id="book" className="scroll-mt-24 py-10">
        <div className="rounded-lg border border-dashed border-line bg-card/60 p-8 text-center">
          <h2 className="font-serif text-3xl font-semibold text-ink">Booking opens soon</h2>
          <p className="mt-2 text-sm text-taupe">{salon.name} hasn&rsquo;t added bookable services yet.</p>
        </div>
      </section>
    );
  }

  if (confirmed) {
    return (
      <section id="book" className="scroll-mt-24 py-10">
        <div className="overflow-hidden rounded-xl border border-success/20 bg-card shadow-sm">
          <div className="flex items-start gap-4 bg-success-light/60 p-6">
            <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-success text-white">
              <CalendarCheck2 className="h-5 w-5" aria-hidden />
            </span>
            <div>
              <h2 className="font-serif text-3xl font-semibold leading-tight text-ink">Request sent</h2>
              <p className="mt-1 text-sm text-taupe">{salon.name} still has to confirm it. Your reference is <strong className="whitespace-nowrap font-mono text-ink">{confirmed.reference}</strong>.{confirmed.email_sent ? " We've emailed you a copy." : " Please save the link below: it is the only way back to this booking."}</p>
            </div>
          </div>
          <dl className="grid gap-px bg-hairline sm:grid-cols-3">
            {[
              { label: "Service", value: salon.services.find((s) => s.id === confirmed.service_id)?.name },
              { label: "With", value: salon.staff.find((s) => s.id === confirmed.staff_id)?.name ?? salon.name },
              { label: "When", value: formatWhen(confirmed.scheduled_at) },
            ].map((row) => (
              <div key={row.label} className="bg-card px-6 py-4">
                <dt className="text-xs text-taupe">{row.label}</dt>
                <dd className="mt-0.5 font-medium text-ink">{row.value}</dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-wrap items-center gap-3 border-t border-hairline px-6 py-4">
            <Link href={`/booking#${confirmed.manage_token}`} className="inline-flex h-10 items-center rounded-sm bg-accent px-4 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-accent/90">
              View, move or cancel
            </Link>
            <Button variant="secondary" onClick={() => setConfirmed(null)}>Book another appointment</Button>
          </div>
        </div>
      </section>
    );
  }

  const step1 = Boolean(service);
  const step3 = Boolean(form.scheduled_at);
  const step4 = Boolean(form.customer_name && form.customer_phone && form.customer_email && form.gender);

  return (
    <section id="book" className="scroll-mt-24 py-10" aria-labelledby="book-heading">
      <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne">Book online</p>
      <h2 id="book-heading" className="mt-2 font-serif text-[2.4rem] font-semibold leading-none text-ink">Book an appointment</h2>

      <form onSubmit={handleSubmit} className="mt-6 overflow-hidden rounded-xl border border-line/80 bg-card shadow-sm">
        <div className="space-y-8 p-5 sm:p-7">
          {/* 1. Service */}
          <fieldset>
            <legend className="sr-only">Service</legend>
            <StepTitle n={1} title="Choose a service" done={step1} />
            <div className="mt-4 space-y-4">
              {grouped.map(([category, items]) => (
                <div key={category}>
                  <p className="mb-2 text-2xs font-semibold uppercase tracking-[0.14em] text-taupe">{category}</p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {items.map((s) => {
                      const active = s.id === form.service_id;
                      return (
                        <label
                          key={s.id}
                          className={cn(
                            "flex cursor-pointer items-start gap-3 rounded-md border p-3.5 transition-colors",
                            active ? "border-accent bg-accent-light/50 ring-1 ring-accent" : "border-line hover:border-accent/40 hover:bg-surface/50"
                          )}
                        >
                          <input type="radio" name="service" value={s.id} checked={active} onChange={() => chooseService(s.id)} className="mt-1 accent-accent" />
                          <span className="min-w-0 flex-1">
                            <span className="block text-sm font-medium text-ink">{s.name}</span>
                            <span className="mt-0.5 flex items-center gap-1 text-xs text-taupe"><Clock3 className="h-3 w-3" aria-hidden /> {s.duration_minutes} min</span>
                          </span>
                          <span className="text-sm font-semibold text-ink">{formatCurrency(s.price)}</span>
                        </label>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          </fieldset>

          {/* 2. Stylist */}
          {team.length > 0 && (
            <fieldset>
              <legend className="sr-only">Stylist</legend>
              <StepTitle n={2} title="Choose who you'd like" done={step1} />
              <div className="mt-4 flex flex-wrap gap-2">
                {[{ id: "", name: "Anyone available", photo_url: null as string | null }, ...team].map((m) => {
                  const active = form.staff_id === m.id;
                  return (
                    <label
                      key={m.id || "any"}
                      className={cn(
                        "flex cursor-pointer items-center gap-2.5 rounded-pill border py-1.5 pl-1.5 pr-4 text-sm transition-colors",
                        active ? "border-accent bg-accent text-white" : "border-line bg-card text-ink hover:border-accent/40"
                      )}
                    >
                      <input type="radio" name="staff" className="sr-only" checked={active} onChange={() => setForm({ ...form, staff_id: m.id, scheduled_at: "" })} />
                      {m.id ? <Avatar name={m.name} src={m.photo_url} size="sm" className="ring-0" /> : (
                        <span className={cn("flex h-8 w-8 items-center justify-center rounded-full", active ? "bg-white/15" : "bg-surface")}>
                          <UserRound className="h-4 w-4" aria-hidden />
                        </span>
                      )}
                      {m.name}
                    </label>
                  );
                })}
              </div>
            </fieldset>
          )}

          {/* 3. When */}
          <fieldset>
            <legend className="sr-only">Date and time</legend>
            <StepTitle n={team.length > 0 ? 3 : 2} title="Pick a time" done={step3} />
            {service ? (
              <TimePicker
                key={`${form.service_id}|${form.staff_id}|${reload}`}
                loadTimes={loadTimes}
                value={form.scheduled_at}
                onChange={(startsAt) => setForm((f) => ({ ...f, scheduled_at: startsAt }))}
              />
            ) : (
              <p className="mt-4 text-sm text-taupe">Choose a service first to see the free times.</p>
            )}
          </fieldset>

          {/* 4. Details */}
          <fieldset>
            <legend className="sr-only">Your details</legend>
            <StepTitle n={team.length > 0 ? 4 : 3} title="Your details" done={step4} />
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <Field label="Full name" htmlFor="book-name">
                <Input id="book-name" required autoComplete="name" value={form.customer_name} onChange={(e) => setForm({ ...form, customer_name: e.target.value })} />
              </Field>
              <Field label="Phone" htmlFor="book-phone">
                <Input id="book-phone" required type="tel" autoComplete="tel" placeholder="+94 7X XXX XXXX" value={form.customer_phone} onChange={(e) => setForm({ ...form, customer_phone: e.target.value })} />
              </Field>
              <Field label="Email" htmlFor="book-email" className="sm:col-span-2">
                <Input id="book-email" required type="email" autoComplete="email" value={form.customer_email} onChange={(e) => setForm({ ...form, customer_email: e.target.value })} />
              </Field>
              <div className="sm:col-span-2">
                <p className="mb-1.5 text-[13px] font-medium text-ink" id="book-for">The appointment is for</p>
                <div className="flex flex-wrap gap-2" role="radiogroup" aria-labelledby="book-for">
                  {GENDER_OPTIONS.map((g) => {
                    const active = form.gender === g.value;
                    return (
                      <label key={g.value} className={cn("cursor-pointer rounded-pill border px-4 py-1.5 text-sm transition-colors", active ? "border-accent bg-accent text-white" : "border-line text-ink hover:border-accent/40")}>
                        <input type="radio" name="gender" className="sr-only" value={g.value} checked={active} onChange={() => setForm({ ...form, gender: g.value })} />
                        {g.label}
                      </label>
                    );
                  })}
                </div>
              </div>
            </div>
          </fieldset>
        </div>

        {/* Summary */}
        <div className="border-t border-line/80 bg-surface/60 p-5 sm:p-7">
          <dl className="grid gap-3 text-sm sm:grid-cols-4">
            <div className="flex items-start gap-2"><Scissors className="mt-0.5 h-4 w-4 text-taupe" aria-hidden /><div><dt className="text-xs text-taupe">Service</dt><dd className="font-medium text-ink">{service ? `${service.name} · ${service.duration_minutes} min` : "Not chosen yet"}</dd></div></div>
            <div className="flex items-start gap-2"><UserRound className="mt-0.5 h-4 w-4 text-taupe" aria-hidden /><div><dt className="text-xs text-taupe">With</dt><dd className="font-medium text-ink">{staff?.name ?? "Anyone available"}</dd></div></div>
            <div className="flex items-start gap-2"><CalendarCheck2 className="mt-0.5 h-4 w-4 text-taupe" aria-hidden /><div><dt className="text-xs text-taupe">When</dt><dd className="font-medium text-ink">{form.scheduled_at ? formatWhen(form.scheduled_at) : "Not chosen yet"}</dd></div></div>
            <div className="flex items-start gap-2"><Wallet className="mt-0.5 h-4 w-4 text-taupe" aria-hidden /><div><dt className="text-xs text-taupe">Pay at the salon</dt><dd className="font-serif text-xl font-semibold text-ink">{service ? formatCurrency(service.price) : "—"}</dd></div></div>
          </dl>
          {error && <p className="mt-4 rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{error}</p>}
          <div className="mt-5 flex flex-col-reverse items-stretch gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-taupe">This is a request until the salon confirms it. No payment is taken online.</p>
            <Button type="submit" size="lg" loading={submitting}>
              {submitting ? "Sending request…" : "Request booking"}
            </Button>
          </div>
        </div>
      </form>
    </section>
  );
}
