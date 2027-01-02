"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { CalendarX2 } from "lucide-react";
import {
  BookingError, cancelClientBooking, getClientBooking, getClientFreeTimes, moveClientBooking, reviewClientBooking,
} from "@/lib/api";
import { ClientBooking } from "@/lib/types";
import { formatCurrency } from "@/lib/format";
import Button from "@/components/ui/Button";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Skeleton from "@/components/ui/Skeleton";
import StatusBadge from "@/components/ui/StatusBadge";
import { useToast } from "@/components/ui/Toast";
import Stars from "@/components/ui/Stars";
import ReviewForm from "./ReviewForm";
import TimePicker from "./TimePicker";
import VisitServiceList from "./VisitServiceList";
import { useT } from "@/lib/i18n/client";
import { msg, type Translate } from "@/lib/i18n/core";

function explain(booking: ClientBooking, t: Translate): string {
  const values = { salon: booking.salon_name };
  switch (booking.status) {
    case "pending":
      return booking.upcoming
        ? t("{salon} still has to confirm this time.", values)
        : t("{salon} never confirmed this time, and it has now passed.", values);
    case "confirmed":
      return booking.upcoming ? t("{salon} is expecting you.", values) : t("This appointment has started or is over.");
    case "completed":
      return t("This visit is complete.");
    case "no_show":
      return t("{salon} marked this appointment as missed.", values);
    case "cancelled":
      return t("This appointment is cancelled.");
  }
}

/** A client's own booking, opened with the code after the # in their private link. */
export default function ClientBookingPanel() {
  const t = useT();
  const { showToast } = useToast();
  const [token, setToken] = useState<string | null>(null);
  const [booking, setBooking] = useState<ClientBooking | null>(null);
  const [failure, setFailure] = useState<{ message: string; notFound: boolean } | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [moving, setMoving] = useState(false);
  const [newTime, setNewTime] = useState("");
  const [reloadTimes, setReloadTimes] = useState(0);
  const [confirmingCancel, setConfirmingCancel] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const read = () => {
      setBooking(null);
      setFailure(null);
      setMoving(false);
      setNewTime("");
      setToken(window.location.hash.slice(1));
      window.scrollTo(0, 0); // the code is no place on the page, so nothing else scrolls there
    };
    read();
    window.addEventListener("hashchange", read);
    return () => window.removeEventListener("hashchange", read);
  }, []);

  useEffect(() => {
    if (!token) return;
    let current = true;
    getClientBooking(token)
      .then((found) => current && setBooking(found))
      .catch((err) => {
        if (!current) return;
        setFailure(
          err instanceof BookingError
            ? { message: err.message, notFound: err.notFound }
            : { message: msg("We couldn't reach the server. Check your connection and try again."), notFound: false }
        );
      });
    return () => {
      current = false;
    };
  }, [token, attempt]);

  const loadTimes = useCallback((from: string, days: number) => getClientFreeTimes(token ?? "", from, days), [token]);

  async function change(action: () => Promise<ClientBooking>, done: string) {
    setBusy(true);
    try {
      setBooking(await action());
      setMoving(false);
      setNewTime("");
      showToast(done, "success");
    } catch (err) {
      showToast(err instanceof BookingError ? t(err.message) : t("We couldn't reach the server. Please try again."), "error");
      if (err instanceof BookingError && err.taken) {
        // The time has gone, or the salon changed the booking: show what is true now.
        setNewTime("");
        setReloadTimes((n) => n + 1);
        if (token) getClientBooking(token).then(setBooking, () => undefined);
      }
    } finally {
      setBusy(false);
      setConfirmingCancel(false);
    }
  }

  if (token === "" || failure?.notFound) {
    return (
      <>
        <h1 className="sr-only">{t("Your booking")}</h1>
        <EmptyState
          icon={CalendarX2}
          title={t("We can't find this booking")}
          description={t("Open the full link from your booking email or confirmation page. If it still doesn't work, please call the salon.")}
          action={<Link href="/search" className="text-sm font-medium text-accent underline underline-offset-4">{t("Find a salon")}</Link>}
        />
      </>
    );
  }

  if (failure) {
    return (
      <ErrorState
        message={failure.message}
        onRetry={() => {
          setFailure(null);
          setAttempt((n) => n + 1);
        }}
      />
    );
  }

  if (!booking) {
    return (
      <div role="status">
        <span className="sr-only">{t("Loading your booking")}</span>
        <Skeleton className="h-10 w-64 rounded-sm" />
        <Skeleton className="mt-6 h-72 rounded-xl" />
      </div>
    );
  }

  const several = booking.services.length > 1;
  const rows: { label: string; value: React.ReactNode }[] = [
    { label: t("When"), value: t("{when} (Sri Lankan time)", { when: t.when(booking.scheduled_at) }) },
    several
      ? { label: t("Services"), value: <VisitServiceList services={booking.services} /> }
      : { label: t("Service"), value: `${booking.service_name} · ${t("{count} min", { count: booking.duration_minutes })}` },
    ...(booking.staff_name && !several ? [{ label: t("With"), value: booking.staff_name }] : []),
    { label: t("Where"), value: booking.salon_address },
    { label: t("Pay at the salon"), value: formatCurrency(booking.price) },
    { label: t("Reference"), value: booking.reference },
  ];

  return (
    <>
      <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne-dark">{t("Your booking")}</p>
      <h1 className="mt-2 font-serif text-[2.4rem] font-semibold leading-none text-ink">{booking.salon_name}</h1>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <StatusBadge status={booking.status} />
        <p className="text-sm text-taupe">{explain(booking, t)}</p>
      </div>
      {booking.upcoming && (
        <p className="mt-3 text-sm text-taupe">
          {booking.can_cancel
            ? t("You can change this booking online until {when}.", { when: t.when(booking.change_until) })
            : t("It is too late to change this booking online. Please call the salon.")}
        </p>
      )}

      <div className="mt-6 overflow-hidden rounded-xl border border-line/80 bg-card shadow-sm">
        <dl className="divide-y divide-hairline">
          {rows.map((row) => (
            <div key={row.label} className="grid gap-0.5 px-5 py-3.5 sm:grid-cols-[150px_1fr] sm:px-7">
              <dt className="text-sm text-taupe">{row.label}</dt>
              <dd className="text-sm font-medium text-ink">{row.value}</dd>
            </div>
          ))}
        </dl>

        {moving && booking.can_move && (
          <div className="border-t border-line/80 p-5 sm:p-7">
            <h2 className="font-serif text-2xl font-semibold text-ink">{t("Pick a new time")}</h2>
            <TimePicker key={reloadTimes} loadTimes={loadTimes} value={newTime} onChange={setNewTime} />
            <p className="mt-4 text-sm text-taupe">{booking.confirms_automatically ? t("You keep your current time until you press the button below. The new one is confirmed at once.") : t("You keep your current time until you press the button below. The salon then has to confirm the new one.")}</p>
            <div className="mt-4 flex flex-wrap gap-3">
              <Button
                loading={busy}
                disabled={!newTime}
                onClick={() => token && change(() => moveClientBooking(token, newTime), t("Your booking has moved"))}
              >
                {newTime ? t("Move to {when}", { when: t.when(newTime) }) : t("Choose a time")}
              </Button>
              <Button variant="ghost" disabled={busy} onClick={() => { setMoving(false); setNewTime(""); }}>{t("Keep current time")}</Button>
            </div>
          </div>
        )}

        {!moving && (booking.can_cancel || (!booking.upcoming && booking.salon_slug)) && (
          <div className="flex flex-wrap gap-3 border-t border-line/80 bg-surface/60 p-5 sm:px-7">
            {booking.can_move && <Button onClick={() => setMoving(true)}>{t("Move to another time")}</Button>}
            {booking.can_cancel && <Button variant="danger-ghost" onClick={() => setConfirmingCancel(true)}>{t("Cancel booking")}</Button>}
            {!booking.upcoming && booking.salon_slug && (
              <Link href={`/salons/${booking.salon_slug}#book`} className="inline-flex h-10 items-center text-sm font-medium text-accent underline underline-offset-4">
                {t("Book again")}
              </Link>
            )}
          </div>
        )}
      </div>

      {booking.can_review && (
        <ReviewForm
          salonName={booking.salon_name}
          busy={busy}
          onSend={(rating, comment) => token && change(() => reviewClientBooking(token, rating, comment), t("Thank you for your review"))}
        />
      )}
      {booking.review && (
        <div className="mt-6 rounded-xl border border-line/80 bg-card p-5 shadow-sm sm:p-7">
          <h2 className="font-serif text-2xl font-semibold text-ink">{t("Your review")}</h2>
          <Stars rating={booking.review.rating} className="mt-3" />
          {booking.review.comment && <p className="mt-2 whitespace-pre-line break-words text-[15px] text-ink">{booking.review.comment}</p>}
        </div>
      )}

      <ConfirmDialog
        open={confirmingCancel}
        title={t("Cancel this booking?")}
        description={t("{service} on {when}. The salon will be told and the time will be free for others.", {
          service: booking.service_name,
          when: t.when(booking.scheduled_at),
        })}
        confirmLabel={t("Cancel booking")}
        loading={busy}
        onConfirm={() => token && change(() => cancelClientBooking(token), t("Your booking is cancelled"))}
        onCancel={() => setConfirmingCancel(false)}
      />
    </>
  );
}
