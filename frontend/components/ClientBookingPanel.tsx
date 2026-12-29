"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { CalendarX2 } from "lucide-react";
import {
  BookingError, cancelClientBooking, getClientBooking, getClientFreeTimes, moveClientBooking, reviewClientBooking,
} from "@/lib/api";
import { ClientBooking } from "@/lib/types";
import { formatCurrency } from "@/lib/format";
import { formatWhen } from "@/lib/salonTime";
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

function explain(booking: ClientBooking): string {
  switch (booking.status) {
    case "pending":
      return booking.can_cancel
        ? `${booking.salon_name} still has to confirm this time.`
        : `${booking.salon_name} never confirmed this time, and it has now passed.`;
    case "confirmed":
      return booking.can_cancel ? `${booking.salon_name} is expecting you.` : "This appointment has started or is over.";
    case "completed":
      return "This visit is complete.";
    case "no_show":
      return `${booking.salon_name} marked this appointment as missed.`;
    case "cancelled":
      return "This appointment is cancelled.";
  }
}

/** A client's own booking, opened with the code after the # in their private link. */
export default function ClientBookingPanel() {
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
            : { message: "We couldn't reach the server. Check your connection and try again.", notFound: false }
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
      showToast(err instanceof BookingError ? err.message : "We couldn't reach the server. Please try again.", "error");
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
        <h1 className="sr-only">Your booking</h1>
        <EmptyState
          icon={CalendarX2}
          title="We can't find this booking"
          description="Open the full link from your booking email or confirmation page. If it still doesn't work, please call the salon."
          action={<Link href="/search" className="text-sm font-medium text-accent underline underline-offset-4">Find a salon</Link>}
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
        <span className="sr-only">Loading your booking</span>
        <Skeleton className="h-10 w-64 rounded-sm" />
        <Skeleton className="mt-6 h-72 rounded-xl" />
      </div>
    );
  }

  const rows = [
    { label: "When", value: `${formatWhen(booking.scheduled_at)} (Sri Lankan time)` },
    { label: "Service", value: `${booking.service_name} · ${booking.duration_minutes} min` },
    ...(booking.staff_name ? [{ label: "With", value: booking.staff_name }] : []),
    { label: "Where", value: booking.salon_address },
    { label: "Pay at the salon", value: formatCurrency(booking.price) },
    { label: "Reference", value: booking.reference },
  ];

  return (
    <>
      <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne-dark">Your booking</p>
      <h1 className="mt-2 font-serif text-[2.4rem] font-semibold leading-none text-ink">{booking.salon_name}</h1>
      <div className="mt-4 flex flex-wrap items-center gap-3">
        <StatusBadge status={booking.status} />
        <p className="text-sm text-taupe">{explain(booking)}</p>
      </div>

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
            <h2 className="font-serif text-2xl font-semibold text-ink">Pick a new time</h2>
            <TimePicker key={reloadTimes} loadTimes={loadTimes} value={newTime} onChange={setNewTime} />
            <p className="mt-4 text-sm text-taupe">You keep your current time until you press the button below. The salon then has to confirm the new one.</p>
            <div className="mt-4 flex flex-wrap gap-3">
              <Button
                loading={busy}
                disabled={!newTime}
                onClick={() => token && change(() => moveClientBooking(token, newTime), "Your booking has moved")}
              >
                {newTime ? `Move to ${formatWhen(newTime)}` : "Choose a time"}
              </Button>
              <Button variant="ghost" disabled={busy} onClick={() => { setMoving(false); setNewTime(""); }}>Keep current time</Button>
            </div>
          </div>
        )}

        {!moving && (booking.can_cancel || booking.salon_slug) && (
          <div className="flex flex-wrap gap-3 border-t border-line/80 bg-surface/60 p-5 sm:px-7">
            {booking.can_move && <Button onClick={() => setMoving(true)}>Move to another time</Button>}
            {booking.can_cancel && <Button variant="danger-ghost" onClick={() => setConfirmingCancel(true)}>Cancel booking</Button>}
            {!booking.can_cancel && booking.salon_slug && (
              <Link href={`/salons/${booking.salon_slug}#book`} className="inline-flex h-10 items-center text-sm font-medium text-accent underline underline-offset-4">
                Book again
              </Link>
            )}
          </div>
        )}
      </div>

      {booking.can_review && (
        <ReviewForm
          salonName={booking.salon_name}
          busy={busy}
          onSend={(rating, comment) => token && change(() => reviewClientBooking(token, rating, comment), "Thank you for your review")}
        />
      )}
      {booking.review && (
        <div className="mt-6 rounded-xl border border-line/80 bg-card p-5 shadow-sm sm:p-7">
          <h2 className="font-serif text-2xl font-semibold text-ink">Your review</h2>
          <Stars rating={booking.review.rating} className="mt-3" />
          {booking.review.comment && <p className="mt-2 whitespace-pre-line break-words text-[15px] text-ink">{booking.review.comment}</p>}
        </div>
      )}

      <ConfirmDialog
        open={confirmingCancel}
        title="Cancel this booking?"
        description={`${booking.service_name} on ${formatWhen(booking.scheduled_at)}. The salon will be told and the time will be free for others.`}
        confirmLabel="Cancel booking"
        loading={busy}
        onConfirm={() => token && change(() => cancelClientBooking(token), "Your booking is cancelled")}
        onCancel={() => setConfirmingCancel(false)}
      />
    </>
  );
}
