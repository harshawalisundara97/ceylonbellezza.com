"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { CalendarDays, Heart } from "lucide-react";
import {
  askForSignInLink, ClientApiError, deleteMyData, downloadMyData, forgetClient, getFavourites, getHistory, getMe, HistoryItem, isSignedIn, signInWithLink, signOutEverywhere,
} from "@/lib/clientAccount";
import { formatCurrency } from "@/lib/format";
import type { SalonSummary } from "@/lib/types";
import Button from "@/components/ui/Button";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Skeleton from "@/components/ui/Skeleton";
import StatusBadge from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/Toast";
import SalonCard from "./SalonCard";
import { useT } from "@/lib/i18n/client";
import { msg } from "@/lib/i18n/core";

const messageOf = (err: unknown) => (err instanceof Error ? err.message : msg("Something went wrong. Please try again."));

function Alert({ children }: { children: string }) {
  return <p className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{children}</p>;
}

function AskForLink({ notice }: { notice: string | null }) {
  const t = useT();
  const [email, setEmail] = useState("");
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [error, setError] = useState(notice);
  const [busy, setBusy] = useState(false);

  async function send(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await askForSignInLink(email);
      setSentTo(email);
    } catch (err) {
      setError(messageOf(err));
    } finally {
      setBusy(false);
    }
  }

  if (sentTo) {
    return (
      <div className="mt-5 max-w-md space-y-3 text-taupe" role="status">
        <p>{t.rich("We’ve sent a link to {email}. It works once, for 30 minutes.", { email: <span className="break-words text-ink">{sentTo}</span> })}</p>
        <p className="text-sm">{t("If nothing arrives, check your spam folder and the spelling of your address.")}</p>
        <Button variant="secondary" onClick={() => setSentTo(null)}>{t("Use another address")}</Button>
      </div>
    );
  }
  return (
    <form className="mt-5 max-w-md space-y-4" onSubmit={send}>
      <p className="text-taupe">{t("Enter the email address you book with. We’ll send you a link that signs you in, so there is no password.")}</p>
      {error && <Alert>{t(error)}</Alert>}
      <Field label={t("Email")} htmlFor="client-email">
        <Input id="client-email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      </Field>
      <Button type="submit" size="lg" className="w-full" loading={busy}>{t("Send me a link")}</Button>
    </form>
  );
}

function YourData({ failed, onDeleted }: { failed: (err: unknown) => void; onDeleted: () => void }) {
  const t = useT();
  const { showToast } = useToast();
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    try {
      await action();
    } catch (err) {
      failed(err);
      showToast(t(messageOf(err)), "error");
    } finally {
      setBusy(false);
      setAsking(false);
    }
  }

  const erase = () =>
    run(async () => {
      await deleteMyData();
      showToast(t("Your data is deleted"), "success");
      onDeleted();
    });

  return (
    <section aria-labelledby="your-data">
      <h2 id="your-data" className="font-serif text-[2rem] font-semibold leading-none text-ink">{t("Your data")}</h2>
      <p className="mt-3 max-w-xl text-sm text-taupe">
        {t("Get a copy of what is kept under your email address, or delete it here and at every salon you booked. For the notes a salon keeps, ask the salon.")}
      </p>
      <div className="mt-4 flex flex-wrap gap-3">
        <Button variant="secondary" disabled={busy} onClick={() => run(downloadMyData)}>{t("Download my data")}</Button>
        <Button variant="danger-ghost" disabled={busy} onClick={() => setAsking(true)}>{t("Delete my data")}</Button>
      </div>
      <ConfirmDialog
        open={asking}
        title={t("Delete all your data?")}
        description={t("Your booking history, reviews, favourites and contact details are removed for good, and links to your bookings stop working. This can't be undone.")}
        confirmLabel={t("Delete my data")}
        loading={busy}
        onConfirm={erase}
        onCancel={() => setAsking(false)}
      />
    </section>
  );
}

function History({ onSignedOut }: { onSignedOut: (notice: string | null) => void }) {
  const t = useT();
  const [email, setEmail] = useState("");
  const [bookings, setBookings] = useState<HistoryItem[] | null>(null);
  const [total, setTotal] = useState(0);
  const [favourites, setFavourites] = useState<SalonSummary[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);

  const failed = useCallback((err: unknown) => {
    if (err instanceof ClientApiError && err.signedOut) onSignedOut(err.message);
    else setError(messageOf(err));
  }, [onSignedOut]);

  const load = useCallback(() => {
    setError(null);
    Promise.all([getMe(), getHistory(), getFavourites()])
      .then(([me, history, salons]) => {
        setEmail(me.email);
        setBookings(history.bookings);
        setTotal(history.total);
        setFavourites(salons);
      })
      .catch(failed);
  }, [failed]);

  useEffect(load, [load]);

  async function loadMore() {
    setLoadingMore(true);
    try {
      const next = await getHistory(bookings?.length ?? 0);
      setBookings((shown) => [...(shown ?? []), ...next.bookings.filter((b) => !shown?.some((s) => s.reference === b.reference))]);
    } catch (err) {
      failed(err);
    } finally {
      setLoadingMore(false);
    }
  }

  if (error && !bookings) return <div className="mt-6"><ErrorState message={error} onRetry={load} /></div>;
  if (!bookings) return <Skeleton className="mt-6 h-72 rounded-lg" />;
  return (
    <div className="mt-4 space-y-10">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-taupe">
        <span className="break-words">{t("Signed in as {email}", { email })}</span>
        <button type="button" className="text-accent underline underline-offset-4" onClick={() => { forgetClient(); onSignedOut(null); }}>{t("Sign out")}</button>
        <button type="button" className="text-accent underline underline-offset-4" onClick={() => signOutEverywhere().then(() => onSignedOut(null), failed)}>
          {t("Sign out on all devices")}
        </button>
      </div>
      {error && <Alert>{t(error)}</Alert>}
      {bookings.length === 0 ? (
        <EmptyState
          icon={CalendarDays}
          title={t("No bookings yet")}
          description={t("Bookings made with this email address appear here.")}
          action={<Link href="/search" className="text-sm font-medium text-accent underline underline-offset-4">{t("Find a salon")}</Link>}
        />
      ) : (
        <div>
          <ul className="divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs">
            {bookings.map((booking) => (
              <li key={booking.reference}>
                <Link href={`/booking#${booking.token}`} className="flex flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 py-4 hover:bg-surface/60">
                  <span className="min-w-0">
                    <span className="block font-semibold text-ink">{booking.salon_name}</span>
                    <span className="block text-sm text-taupe">{booking.service_name}, {t.when(booking.scheduled_at)}</span>
                  </span>
                  <span className="flex items-center gap-4 text-sm text-ink">{formatCurrency(booking.price)} <StatusBadge status={booking.status} /></span>
                </Link>
              </li>
            ))}
          </ul>
          {bookings.length < total && <Button variant="secondary" className="mt-4" loading={loadingMore} onClick={loadMore}>{t("Show older bookings")}</Button>}
        </div>
      )}
      <section aria-labelledby="favourites">
        <h2 id="favourites" className="font-serif text-[2rem] font-semibold leading-none text-ink">{t("Favourite salons")}</h2>
        {favourites.length === 0 ? (
          <p className="mt-3 flex items-center gap-2 text-sm text-taupe"><Heart className="h-4 w-4" aria-hidden /> {t("Save a salon on its page and it appears here.")}</p>
        ) : (
          <div className="mt-5 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {favourites.map((salon) => <SalonCard key={salon.id} salon={salon} />)}
          </div>
        )}
      </section>
      <YourData failed={failed} onDeleted={() => onSignedOut(null)} />
    </div>
  );
}

export default function ClientAccount() {
  const t = useT();
  const [view, setView] = useState<"loading" | "link" | "ask" | "history">("loading");
  const [link, setLink] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const read = () => {
      const token = window.location.hash.slice(1);
      setLink(token);
      setView(token ? "link" : isSignedIn() ? "history" : "ask");
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  const signedOut = useCallback((message: string | null) => {
    setNotice(message);
    setView("ask");
  }, []);

  async function continueWithLink() {
    setBusy(true);
    try {
      await signInWithLink(link);
      setView("history");
    } catch (err) {
      signedOut(messageOf(err));
    } finally {
      setBusy(false);
      // A used link is no good any more, so it shouldn't stay in the address or the history.
      window.history.replaceState(null, "", window.location.pathname);
    }
  }

  if (view === "loading") return <Skeleton className="mt-6 h-72 rounded-lg" />;
  if (view === "history") return <History onSignedOut={signedOut} />;
  if (view === "ask") return <AskForLink notice={notice} />;
  // A button, because some mail programs open links by themselves and would use it up.
  return (
    <div className="mt-5 max-w-md space-y-4">
      <p className="text-taupe">{t("Continue to see your bookings and favourite salons.")}</p>
      <Button size="lg" className="w-full" loading={busy} onClick={continueWithLink}>{t("Sign in")}</Button>
    </div>
  );
}
