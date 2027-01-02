"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { CalendarCheck2, Check, Clock3, Scissors, UserRound, Wallet } from "lucide-react";
import { BookingError, createBooking, getFreeTimes } from "@/lib/api";
import { CreatedBooking, MOST_SERVICES, SalonDetail } from "@/lib/types";
import { formatCurrency } from "@/lib/format";
import { useToast } from "@/components/ui/Toast";
import Input from "@/components/ui/Input";
import Field from "@/components/ui/Field";
import Button from "@/components/ui/Button";
import Avatar from "@/components/ui/Avatar";
import { cn } from "@/components/ui/cn";
import { SELECT_SERVICE_EVENT } from "./BookServiceButton";
import TimePicker from "./TimePicker";
import VisitServiceList from "./VisitServiceList";
import { useT } from "@/lib/i18n/client";
import { msg } from "@/lib/i18n/core";

type Gender = "" | "male" | "female" | "other" | "child";

const EMPTY_FORM = {
  /** In the order they are done. An empty stylist means anyone who is free. */
  choices: [] as { service_id: string; option_id: string | null; staff_id: string }[],
  scheduled_at: "",
  customer_name: "",
  customer_phone: "",
  customer_email: "",
  gender: "" as Gender,
};

const GENDER_OPTIONS: { value: Exclude<Gender, "">; label: string }[] = [
  { value: "female", label: msg("Woman") },
  { value: "male", label: msg("Man") },
  { value: "child", label: msg("Child") },
  { value: "other", label: msg("Other") },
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
  const t = useT();
  const { showToast } = useToast();
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState<string | null>(null);
  const [confirmed, setConfirmed] = useState<CreatedBooking | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [reload, setReload] = useState(0);

  const loadTimes = useCallback(
    (from: string, days: number) =>
      getFreeTimes(salon.slug, form.choices.map((c) => ({ ...c, staff_id: c.staff_id || null })), from, days),
    [salon.slug, form.choices]
  );

  /** The free times depend on the services and stylists, so changing any of them clears the time. */
  function setService(id: string, wanted: boolean) {
    setForm((f) => {
      const others = f.choices.filter((c) => c.service_id !== id);
      const has = others.length < f.choices.length;
      if (has === wanted || (wanted && others.length >= MOST_SERVICES)) return f;
      return { ...f, choices: wanted ? [...others, { service_id: id, option_id: null, staff_id: "" }] : others, scheduled_at: "" };
    });
  }

  const setChoice = (serviceId: string, change: { option_id: string } | { staff_id: string }) =>
    setForm((f) => ({
      ...f,
      choices: f.choices.map((c) => (c.service_id === serviceId ? { ...c, ...change } : c)),
      scheduled_at: "",
    }));

  useEffect(() => {
    function onSelect(event: Event) {
      const id = (event as CustomEvent<string>).detail;
      setConfirmed(null);
      setService(id, true);
    }
    window.addEventListener(SELECT_SERVICE_EVENT, onSelect);
    return () => window.removeEventListener(SELECT_SERVICE_EVENT, onSelect);
  }, [salon]);

  const rules = salon.booking_rules;
  const chosen = form.choices.flatMap((choice) => {
    const service = salon.services.find((s) => s.id === choice.service_id);
    if (!service) return [];
    const team = salon.staff.filter((s) => s.service_ids.includes(service.id));
    const option = service.options.find((o) => o.id === choice.option_id) ?? null;
    const { price, duration_minutes: minutes } = option ?? service; // until an option is chosen, the lowest
    return [{
      service, option, price, minutes, team,
      name: option ? `${service.name} (${option.name})` : service.name,
      stylist: team.find((s) => s.id === choice.staff_id) ?? null,
    }];
  });
  const several = chosen.length > 1;
  const full = chosen.length >= MOST_SERVICES;
  const minutes = chosen.reduce((sum, c) => sum + c.minutes, 0);
  const price = chosen.reduce((sum, c) => sum + c.price, 0);
  const undecided = chosen.find((c) => c.service.options.length > 0 && !c.option)?.service;
  const fromPrice = undecided ? t("From {price}", { price: formatCurrency(price) }) : formatCurrency(price);
  const withTeam = chosen.filter((c) => c.team.length > 0);

  const grouped = useMemo(() => {
    const groups = new Map<string, typeof salon.services>();
    for (const s of salon.services) groups.set(s.category, [...(groups.get(s.category) ?? []), s]);
    return Array.from(groups.entries());
  }, [salon]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (chosen.length === 0) return setError(msg("Choose a service to book."));
    if (undecided) return setError(msg("Choose an option for each service that has them."));
    if (!form.scheduled_at) return setError(msg("Choose a time."));
    if (!form.gender) return setError(msg("Tell us who the appointment is for."));
    setSubmitting(true);
    try {
      const booking = await createBooking(salon.slug, {
        services: form.choices.map((c) => ({ ...c, staff_id: c.staff_id || null })),
        scheduled_at: form.scheduled_at,
        customer_name: form.customer_name,
        customer_phone: form.customer_phone,
        customer_email: form.customer_email,
        gender: form.gender as Exclude<Gender, "">,
      });
      setConfirmed(booking);
      setForm(EMPTY_FORM);
      showToast(booking.status === "confirmed" ? t("Booking confirmed") : t("Booking request sent"), "success");
      document.getElementById("book")?.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      const message = err instanceof Error ? err.message : msg("Booking failed");
      setError(message);
      if (err instanceof BookingError && err.taken) {
        setForm((f) => ({ ...f, scheduled_at: "" }));
        setReload((n) => n + 1);
      }
      showToast(t(message), "error");
    } finally {
      setSubmitting(false);
    }
  }

  if (salon.services.length === 0) {
    return (
      <section id="book" className="scroll-mt-24 py-10">
        <div className="rounded-lg border border-dashed border-line bg-card/60 p-8 text-center">
          <h2 className="font-serif text-3xl font-semibold text-ink">{t("Booking opens soon")}</h2>
          <p className="mt-2 text-sm text-taupe">{t("{salon} hasn’t added bookable services yet.", { salon: salon.name })}</p>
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
              <h2 className="font-serif text-3xl font-semibold leading-tight text-ink">{confirmed.status === "confirmed" ? t("You're booked") : t("Request sent")}</h2>
              <p className="mt-1 text-sm text-taupe">
                {t.rich(confirmed.status === "confirmed" ? "{salon} is expecting you. Your reference is {reference}." : "{salon} still has to confirm it. Your reference is {reference}.", {
                  salon: salon.name,
                  reference: <strong className="whitespace-nowrap font-mono text-ink">{confirmed.reference}</strong>,
                })}{" "}
                {confirmed.email_sent ? t("We're emailing you a copy. If it doesn't arrive, keep the link below: it is the way back to this booking.") : t("Please save the link below: it is the only way back to this booking.")}
              </p>
            </div>
          </div>
          <dl className={cn("grid gap-px bg-hairline", confirmed.services.length > 1 ? "sm:grid-cols-2" : "sm:grid-cols-3")}>
            {[
              ...(confirmed.services.length > 1
                ? [{ label: t("Services"), value: <VisitServiceList services={confirmed.services} /> }]
                : [
                    { label: t("Service"), value: confirmed.services[0].service_name },
                    { label: t("With"), value: confirmed.services[0].staff_name ?? salon.name },
                  ]),
              { label: t("When"), value: t.when(confirmed.scheduled_at) },
            ].map((row) => (
              <div key={row.label} className="bg-card px-6 py-4">
                <dt className="text-xs text-taupe">{row.label}</dt>
                <dd className="mt-0.5 font-medium text-ink">{row.value}</dd>
              </div>
            ))}
          </dl>
          <div className="flex flex-wrap items-center gap-3 border-t border-hairline px-6 py-4">
            <Link href={`/booking#${confirmed.manage_token}`} className="inline-flex h-10 items-center rounded-sm bg-accent px-4 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-accent/90">
              {t("View, move or cancel")}
            </Link>
            <Button variant="secondary" onClick={() => setConfirmed(null)}>{t("Book another appointment")}</Button>
          </div>
        </div>
      </section>
    );
  }

  const step1 = chosen.length > 0 && !undecided;
  const step3 = Boolean(form.scheduled_at);
  const step4 = Boolean(form.customer_name && form.customer_phone && form.customer_email && form.gender);

  return (
    <section id="book" className="scroll-mt-24 py-10" aria-labelledby="book-heading">
      <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne-dark">{t("Book online")}</p>
      <h2 id="book-heading" className="mt-2 font-serif text-[2.4rem] font-semibold leading-none text-ink">{t("Book an appointment")}</h2>

      <form onSubmit={handleSubmit} className="mt-6 overflow-hidden rounded-xl border border-line/80 bg-card shadow-sm">
        <div className="space-y-8 p-5 sm:p-7">
          {/* 1. Service */}
          <fieldset>
            <legend className="sr-only">{t("Services")}</legend>
            <StepTitle n={1} title={salon.services.length > 1 ? t("Choose up to {count} services", { count: Math.min(MOST_SERVICES, salon.services.length) }) : t("Choose a service")} done={step1} />
            <div className="mt-4 space-y-4">
              {grouped.map(([category, items]) => (
                <div key={category}>
                  <p className="mb-2 text-2xs font-semibold uppercase tracking-[0.14em] text-taupe">{category}</p>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {items.map((s) => {
                      const active = form.choices.some((c) => c.service_id === s.id);
                      const closed = full && !active;
                      return (
                        <div
                          key={s.id}
                          className={cn(
                            "rounded-md border transition-colors",
                            closed && "border-hairline bg-surface/50",
                            active && "border-accent bg-accent-light/50 ring-1 ring-accent",
                            !active && !closed && "border-line hover:border-accent/40 hover:bg-surface/50"
                          )}
                        >
                          <label className={cn("flex items-start gap-3 p-3.5", closed ? "cursor-not-allowed" : "cursor-pointer")}>
                            <input type="checkbox" name="service" value={s.id} checked={active} disabled={closed} onChange={(e) => setService(s.id, e.target.checked)} className="mt-1 accent-accent" />
                            <span className="min-w-0 flex-1">
                              <span className="block text-sm font-medium text-ink">{s.name}</span>
                              <span className="mt-0.5 flex items-center gap-1 text-xs text-taupe"><Clock3 className="h-3 w-3" aria-hidden /> {s.options.length > 0 ? t("{count} options", { count: s.options.length }) : t("{count} min", { count: s.duration_minutes })}</span>
                            </span>
                            <span className="text-sm font-semibold text-ink">{s.options.length > 0 ? t("From {price}", { price: formatCurrency(s.price) }) : formatCurrency(s.price)}</span>
                          </label>
                          {active && s.options.length > 0 && (
                            <div role="radiogroup" aria-label={t("Option for {service}", { service: s.name })} className="space-y-1 border-t border-accent/20 px-3.5 py-2.5">
                              {s.options.map((o) => (
                                <label key={o.id} className="flex cursor-pointer items-start gap-3 py-1 text-sm text-ink">
                                  <input type="radio" name={`option-${s.id}`} checked={form.choices.some((c) => c.option_id === o.id)} onChange={() => setChoice(s.id, { option_id: o.id })} className="mt-1 accent-accent" />
                                  <span className="min-w-0 flex-1 break-words">{o.name} <span className="text-xs text-taupe">{t("{count} min", { count: o.duration_minutes })}</span></span>
                                  <span className="shrink-0 font-medium">{formatCurrency(o.price)}</span>
                                </label>
                              ))}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
            <div className="text-sm" aria-live="polite">
              {several && (
                <>
                  <p className="mt-4 font-medium text-ink">{undecided ? t("Choose an option for {service}.", { service: undecided.name }) : t("{count} services, {minutes} min, {price}", { count: chosen.length, minutes, price: formatCurrency(price) })}</p>
                  <p className="mt-0.5 text-taupe">{t("They follow each other in the order you chose them.")} {full && t("This is the most for one visit.")}</p>
                </>
              )}
            </div>
          </fieldset>

          {/* 2. Stylist, for each service */}
          {withTeam.length > 0 && (
            <fieldset>
              <legend className="sr-only">{t("Stylist")}</legend>
              <StepTitle n={2} title={t("Choose who you'd like")} done={step1} />
              {withTeam.map(({ service, team, stylist }) => (
                <div key={service.id} className="mt-4" role="radiogroup" aria-label={t("Stylist for {service}", { service: service.name })}>
                  {several && <p className="mb-2 text-sm text-taupe">{service.name}</p>}
                  <div className="flex flex-wrap gap-2">
                    {[{ id: "", name: t("Anyone available"), photo_url: null as string | null }, ...team].map((m) => {
                      const active = (stylist?.id ?? "") === m.id;
                      return (
                        <label
                          key={m.id || "any"}
                          className={cn(
                            "relative flex cursor-pointer items-center gap-2.5 rounded-pill border py-1.5 pl-1.5 pr-4 text-sm transition-colors",
                            "has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-champagne-dark has-[:focus-visible]:ring-offset-2",
                            active ? "border-accent bg-accent text-white" : "border-line bg-card text-ink hover:border-accent/40"
                          )}
                        >
                          <input type="radio" name={`staff-${service.id}`} className="sr-only" checked={active} onChange={() => setChoice(service.id, { staff_id: m.id })} />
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
                </div>
              ))}
            </fieldset>
          )}

          {/* 3. When */}
          <fieldset>
            <legend className="sr-only">{t("Date and time")}</legend>
            <StepTitle n={withTeam.length > 0 ? 3 : 2} title={t("Pick a time")} done={step3} />
            <p className="mt-3 text-sm text-taupe">
              {t("Book up to {days} days ahead.", { days: rules.days_ahead })}{" "}
              {rules.notice_hours > 0 && `${t("Book at least {hours} h before the appointment.", { hours: rules.notice_hours })} `}
              {rules.change_notice_hours > 0
                ? t("You can cancel or move your booking online until {hours} h before it starts.", { hours: rules.change_notice_hours })
                : t("You can cancel or move your booking online until it starts.")}
            </p>
            {step1 ? (
              <TimePicker
                key={`${form.choices.map((c) => `${c.service_id}:${c.option_id}:${c.staff_id}`).join("|")}|${reload}`}
                loadTimes={loadTimes}
                value={form.scheduled_at}
                onChange={(startsAt) => setForm((f) => ({ ...f, scheduled_at: startsAt }))}
              />
            ) : (
              <p className="mt-4 text-sm text-taupe">{undecided ? t("Choose an option for {service} to see the free times.", { service: undecided.name }) : t("Choose a service first to see the free times.")}</p>
            )}
          </fieldset>

          {/* 4. Details */}
          <fieldset>
            <legend className="sr-only">{t("Your details")}</legend>
            <StepTitle n={withTeam.length > 0 ? 4 : 3} title={t("Your details")} done={step4} />
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <Field label={t("Full name")} htmlFor="book-name">
                <Input id="book-name" required autoComplete="name" value={form.customer_name} onChange={(e) => setForm({ ...form, customer_name: e.target.value })} />
              </Field>
              <Field label={t("Phone")} htmlFor="book-phone">
                <Input id="book-phone" required type="tel" autoComplete="tel" placeholder="+94 7X XXX XXXX" value={form.customer_phone} onChange={(e) => setForm({ ...form, customer_phone: e.target.value })} />
              </Field>
              <Field label={t("Email")} htmlFor="book-email" className="sm:col-span-2">
                <Input id="book-email" required type="email" autoComplete="email" value={form.customer_email} onChange={(e) => setForm({ ...form, customer_email: e.target.value })} />
              </Field>
              <div className="sm:col-span-2">
                <p className="mb-1.5 text-[13px] font-medium text-ink" id="book-for">{t("The appointment is for")}</p>
                <div className="flex flex-wrap gap-2" role="radiogroup" aria-labelledby="book-for">
                  {GENDER_OPTIONS.map((g) => {
                    const active = form.gender === g.value;
                    return (
                      <label key={g.value} className={cn("relative cursor-pointer rounded-pill border px-4 py-1.5 text-sm transition-colors has-[:focus-visible]:ring-2 has-[:focus-visible]:ring-champagne-dark has-[:focus-visible]:ring-offset-2", active ? "border-accent bg-accent text-white" : "border-line text-ink hover:border-accent/40")}>
                        <input type="radio" name="gender" className="sr-only" value={g.value} checked={active} onChange={() => setForm({ ...form, gender: g.value })} />
                        {t(g.label)}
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
          <div className="grid gap-3 text-sm sm:grid-cols-4">
            <div className="flex items-start gap-2"><Scissors className="mt-0.5 h-4 w-4 text-taupe" aria-hidden /><div><p className="text-xs text-taupe">{several ? t("Services") : t("Service")}</p>{chosen.length === 0 && <p className="font-medium text-ink">{t("Not chosen yet")}</p>}{chosen.map((c) => <p key={c.service.id} className="break-words font-medium text-ink">{c.service === undecided ? c.name : `${c.name} · ${t("{count} min", { count: c.minutes })}`}</p>)}</div></div>
            <div className="flex items-start gap-2"><UserRound className="mt-0.5 h-4 w-4 text-taupe" aria-hidden /><div><p className="text-xs text-taupe">{t("With")}</p><p className="font-medium text-ink">{[...new Set(chosen.map((c) => c.stylist?.name ?? t("Anyone available")))].join(", ") || t("Anyone available")}</p></div></div>
            <div className="flex items-start gap-2"><CalendarCheck2 className="mt-0.5 h-4 w-4 text-taupe" aria-hidden /><div><p className="text-xs text-taupe">{t("When")}</p><p className="font-medium text-ink">{form.scheduled_at ? t.when(form.scheduled_at) : t("Not chosen yet")}</p></div></div>
            <div className="flex items-start gap-2"><Wallet className="mt-0.5 h-4 w-4 text-taupe" aria-hidden /><div><p className="text-xs text-taupe">{t("Pay at the salon")}</p><p className="font-serif text-xl font-semibold text-ink">{chosen.length > 0 ? fromPrice : "—"}</p></div></div>
          </div>
          {error && <p className="mt-4 rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{t(error)}</p>}
          <div className="mt-5 flex flex-col-reverse items-stretch gap-3 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-xs text-taupe">{rules.confirms_automatically ? t("Your booking is confirmed at once. No payment is taken online.") : t("This is a request until the salon confirms it. No payment is taken online.")}</p>
            <Button type="submit" size="lg" loading={submitting}>
              {rules.confirms_automatically ? (submitting ? t("Booking…") : t("Book now")) : submitting ? t("Sending request…") : t("Request booking")}
            </Button>
          </div>
        </div>
      </form>
    </section>
  );
}
