"use client";

import Link from "next/link";
import { useState } from "react";
import { CalendarClock, Check, CheckCheck, Clock3, Mail, Phone, Scissors, UserRound, XCircle, RotateCcw } from "lucide-react";
import Modal from "@/components/ui/Modal";
import Button from "@/components/ui/Button";
import Avatar from "@/components/ui/Avatar";
import StatusBadge from "@/components/ui/StatusBadge";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { useToast } from "@/components/ui/Toast";
import { formatCurrency } from "@/lib/format";
import { BookingStatus, DashboardBooking, clientKey, formatDate, formatTime } from "@/lib/adminData";

interface BookingDetailModalProps {
  booking: DashboardBooking | null;
  durationMinutes?: number;
  price?: number;
  onClose: () => void;
  onStatusChanged: (updated: DashboardBooking) => void;
}

const SUCCESS_MESSAGE: Record<BookingStatus, string> = {
  pending: "Booking moved back to pending",
  confirmed: "Booking confirmed",
  completed: "Booking marked as completed",
  cancelled: "Booking cancelled",
};

export async function updateBookingStatus(booking: DashboardBooking, status: BookingStatus): Promise<DashboardBooking> {
  const updated = await adminFetch<{ status: BookingStatus }>(`/dashboard/bookings/${booking.id}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
  return { ...booking, status: updated.status };
}

function DetailRow({ icon: Icon, label, children }: { icon: typeof Clock3; label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start gap-3 py-2.5">
      <Icon className="mt-0.5 h-4 w-4 shrink-0 text-taupe" aria-hidden />
      <dt className="w-24 shrink-0 text-[13px] text-taupe">{label}</dt>
      <dd className="min-w-0 flex-1 text-sm text-ink">{children}</dd>
    </div>
  );
}

export default function BookingDetailModal({ booking, durationMinutes, price, onClose, onStatusChanged }: BookingDetailModalProps) {
  const [updating, setUpdating] = useState<BookingStatus | null>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const { showToast } = useToast();

  async function changeStatus(status: BookingStatus) {
    if (!booking) return;
    setUpdating(status);
    try {
      const updated = await updateBookingStatus(booking, status);
      onStatusChanged(updated);
      showToast(SUCCESS_MESSAGE[status], "success");
      setConfirmCancel(false);
      onClose();
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't update the booking. Try again.", "error");
    } finally {
      setUpdating(null);
    }
  }

  const status = booking?.status;
  const end = booking && durationMinutes ? new Date(new Date(booking.scheduled_at).getTime() + durationMinutes * 60_000) : null;

  const footer = booking && (
    <>
      {(status === "pending" || status === "confirmed") && (
        <Button variant="danger-ghost" className="sm:mr-auto" onClick={() => setConfirmCancel(true)} disabled={updating !== null}>
          <XCircle className="h-4 w-4" aria-hidden /> Cancel booking
        </Button>
      )}
      {(status === "cancelled" || status === "completed") && (
        <Button variant="ghost" className="sm:mr-auto" onClick={() => changeStatus("pending")} loading={updating === "pending"} disabled={updating !== null}>
          <RotateCcw className="h-4 w-4" aria-hidden /> Reopen as pending
        </Button>
      )}
      {status === "pending" && (
        <>
          <Button variant="secondary" onClick={() => changeStatus("completed")} loading={updating === "completed"} disabled={updating !== null}>
            Mark completed
          </Button>
          <Button onClick={() => changeStatus("confirmed")} loading={updating === "confirmed"} disabled={updating !== null}>
            <Check className="h-4 w-4" aria-hidden /> Confirm booking
          </Button>
        </>
      )}
      {status === "confirmed" && (
        <Button onClick={() => changeStatus("completed")} loading={updating === "completed"} disabled={updating !== null}>
          <CheckCheck className="h-4 w-4" aria-hidden /> Mark completed
        </Button>
      )}
      {(status === "cancelled" || status === "completed") && (
        <Button variant="secondary" onClick={onClose}>
          Close
        </Button>
      )}
    </>
  );

  return (
    <>
      <Modal open={booking !== null && !confirmCancel} onClose={onClose} title="Appointment" footer={footer}>
        {booking && (
          <div>
            <div className="flex items-center gap-4 rounded-md bg-surface/70 p-4">
              <Avatar name={booking.customer_name} size="lg" />
              <div className="min-w-0 flex-1">
                <p className="truncate font-serif text-2xl font-semibold leading-tight text-ink">{booking.customer_name}</p>
                <Link
                  href={`/admin/clients?client=${encodeURIComponent(clientKey(booking))}`}
                  className="text-[13px] font-medium text-accent underline-offset-4 hover:underline"
                >
                  View client history
                </Link>
              </div>
              <StatusBadge status={booking.status} />
            </div>

            <dl className="mt-3 divide-y divide-hairline">
              <DetailRow icon={CalendarClock} label="When">
                <span className="font-medium">{formatDate(booking.scheduled_at, { weekday: "long", day: "numeric", month: "long" })}</span>
                <span className="ml-2 font-mono text-[13px] text-taupe">
                  {formatTime(booking.scheduled_at)}
                  {end && `–${end.toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })}`}
                </span>
              </DetailRow>
              <DetailRow icon={Scissors} label="Service">
                {booking.service_name}
                {(durationMinutes || price !== undefined) && (
                  <span className="ml-2 text-taupe">
                    {durationMinutes ? `${durationMinutes} min` : ""}
                    {durationMinutes && price !== undefined ? " · " : ""}
                    {price !== undefined ? formatCurrency(price) : ""}
                  </span>
                )}
              </DetailRow>
              <DetailRow icon={UserRound} label="With">
                {booking.staff_name ?? <span className="text-taupe">Any available stylist</span>}
              </DetailRow>
              <DetailRow icon={Phone} label="Phone">
                <a href={`tel:${booking.customer_phone.replace(/\s+/g, "")}`} className="font-mono text-[13px] hover:text-accent">
                  {booking.customer_phone}
                </a>
              </DetailRow>
              <DetailRow icon={Mail} label="Email">
                <a href={`mailto:${booking.customer_email}`} className="break-all hover:text-accent">
                  {booking.customer_email}
                </a>
              </DetailRow>
            </dl>
          </div>
        )}
      </Modal>
      <ConfirmDialog
        open={confirmCancel}
        title="Cancel this booking?"
        description={
          booking ? (
            <>
              {booking.customer_name}&rsquo;s {booking.service_name} on {formatDate(booking.scheduled_at, { day: "numeric", month: "short" })} at{" "}
              {formatTime(booking.scheduled_at)} will be marked as cancelled. You can reopen it later.
            </>
          ) : null
        }
        confirmLabel="Cancel booking"
        loading={updating === "cancelled"}
        onConfirm={() => changeStatus("cancelled")}
        onCancel={() => setConfirmCancel(false)}
      />
    </>
  );
}
