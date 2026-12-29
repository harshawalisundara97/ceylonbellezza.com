"use client";

import Link from "next/link";
import { useState } from "react";
import { CalendarCheck2, CheckCircle2, Images, Scissors, UsersRound } from "lucide-react";
import { createLead } from "@/lib/api";
import SiteFrame from "@/components/SiteFrame";
import Input from "@/components/ui/Input";
import Textarea from "@/components/ui/Textarea";
import Field from "@/components/ui/Field";
import Button from "@/components/ui/Button";
import { useT } from "@/lib/i18n/client";
import { msg } from "@/lib/i18n/core";

const EMPTY_FORM = { contact_name: "", contact_phone: "", contact_email: "", message: "" };

const FEATURES = [
  { icon: CalendarCheck2, title: msg("Online bookings"), text: msg("Clients book from your salon page. Confirm requests and track the day in a team calendar.") },
  { icon: Scissors, title: msg("Your service menu"), text: msg("List every service with its price and length, grouped the way your salon works.") },
  { icon: UsersRound, title: msg("Team and hours"), text: msg("Profiles for each stylist, with the days and hours they work.") },
  { icon: Images, title: msg("A page that shows your work"), text: msg("Photos, your story and contact details on a page of your own.") },
];

const STEPS = [msg("Send us your details"), msg("We review and set up your salon"), msg("Sign in and start taking bookings")];

export default function JoinPage() {
  const t = useT();
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await createLead(form);
      setSuccess(true);
      setForm(EMPTY_FORM);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("Submission failed"));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <SiteFrame>
      <section className="mx-auto grid max-w-6xl gap-12 px-5 py-12 sm:px-8 sm:py-16 lg:grid-cols-[1.1fr_1fr] lg:gap-16">
        <div>
          <p className="flex items-center gap-3 text-2xs font-semibold uppercase tracking-[0.2em] text-champagne-dark">
            <span className="h-px w-8 bg-champagne" aria-hidden /> {t("For salon owners")}
          </p>
          <h1 className="mt-5 font-serif text-[2.8rem] font-semibold leading-[1] text-ink sm:text-[3.6rem]">
            {t.rich("List your salon on {name}", { name: <span className="italic text-accent">Ceylon Bellezza</span> })}
          </h1>
          <p className="mt-5 max-w-lg text-[17px] leading-relaxed text-taupe">
            {t("Get a booking page for your salon and a console to run your appointments, services and team.")}
          </p>

          <ul className="mt-10 grid gap-6 sm:grid-cols-2">
            {FEATURES.map(({ icon: Icon, title, text }) => (
              <li key={title}>
                <span className="flex h-10 w-10 items-center justify-center rounded-md bg-accent text-champagne">
                  <Icon className="h-5 w-5" aria-hidden />
                </span>
                <p className="mt-3 font-semibold text-ink">{t(title)}</p>
                <p className="mt-1 text-sm leading-relaxed text-taupe">{text}</p>
              </li>
            ))}
          </ul>

          <div className="mt-10 rounded-lg border border-line/80 bg-surface/60 p-5">
            <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-taupe">{t("What happens next")}</p>
            <ol className="mt-3 space-y-2.5">
              {STEPS.map((step, i) => (
                <li key={step} className="flex items-center gap-3 text-sm text-ink">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-card font-serif text-sm font-semibold text-accent ring-1 ring-line">{i + 1}</span>
                  {step}
                </li>
              ))}
            </ol>
          </div>
        </div>

        <div className="lg:pt-6">
          <div className="overflow-hidden rounded-xl border border-line/80 bg-card shadow-md lg:sticky lg:top-28">
            <span className="block h-1 bg-gradient-to-r from-accent via-champagne to-accent" aria-hidden />
            {success ? (
              <div className="p-8 text-center">
                <CheckCircle2 className="mx-auto h-12 w-12 text-success" aria-hidden />
                <h2 className="mt-4 font-serif text-3xl font-semibold text-ink">{t("Thanks for reaching out")}</h2>
                <p className="mt-2 text-taupe">{t("We’ll review your details and get back to you soon.")}</p>
                <Link href="/" className="mt-6 inline-block text-sm font-medium text-accent hover:underline">{t("Back to Ceylon Bellezza")}</Link>
              </div>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-4 p-6 sm:p-8">
                <div>
                  <h2 className="font-serif text-[2rem] font-semibold leading-tight text-ink">{t("Tell us about your salon")}</h2>
                  <p className="mt-1 text-sm text-taupe">{t("It takes a minute. There’s no commitment.")}</p>
                </div>
                {error && <p className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{t(error)}</p>}
                <Field label={t("Your name")} htmlFor="join-name">
                  <Input id="join-name" required autoComplete="name" value={form.contact_name} onChange={(e) => setForm({ ...form, contact_name: e.target.value })} />
                </Field>
                <div className="grid gap-4 sm:grid-cols-2">
                  <Field label={t("Phone")} htmlFor="join-phone">
                    <Input id="join-phone" required type="tel" autoComplete="tel" value={form.contact_phone} onChange={(e) => setForm({ ...form, contact_phone: e.target.value })} />
                  </Field>
                  <Field label={t("Email")} htmlFor="join-email">
                    <Input id="join-email" required type="email" autoComplete="email" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} />
                  </Field>
                </div>
                <Field label={t("About your salon")} htmlFor="join-message" optional>
                  <Textarea id="join-message" rows={4} placeholder={t("Salon name, city, how many chairs, what you specialise in…")} value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} />
                </Field>
                <Button type="submit" size="lg" loading={submitting} className="w-full">
                  {submitting ? t("Sending…") : t("Send my details")}
                </Button>
                <p className="text-center text-xs text-taupe">
                  {t("Already listed?")} <Link href="/admin/login" className="font-medium text-accent hover:underline">{t("Sign in to your salon console")}</Link>
                </p>
              </form>
            )}
          </div>
        </div>
      </section>
    </SiteFrame>
  );
}
