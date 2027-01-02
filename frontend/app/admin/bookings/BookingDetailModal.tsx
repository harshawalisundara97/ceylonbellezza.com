"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { Banknote, CalendarClock, Check, CheckCheck, Clock3, Hash, Mail, Phone, Scissors, UserRound, UserX, XCircle, RotateCcw } from "lucide-react";
import Modal from "@/components/ui/Modal";
import Button from "@/components/ui/Button";
import Avatar from "@/components/ui/Avatar";
import StatusBadge from "@/components/ui/StatusBadge";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { useToast } from "@/components/ui/Toast";
import { formatCurrency, formatMoney } from "@/lib/format";
import { BookingStatus, DashboardBooking } from "@/lib/adminData";
import { formatDate, formatTime } from "@/lib/salonTime";
import { useAdminSalon } from "@/components/admin/AdminSalonContext";
import ReceiptModal from "@/components/admin/ReceiptModal";
import TakePaymentModal from "@/components/admin/TakePaymentModal";
import { fetchBookingSales, Sale } from "@/lib/sales";
import ChangeBookingModal from "./ChangeBookingModal";

interface BookingDetailModalProps {
  booking: DashboardBooking | null;
  onClose: () => void;
  onChanged: (updated: DashboardBooking) => void;
}

const SUCCESS_MESSAGE: Record<BookingStatus, string> = {
  pending: "Booking moved back to pending",
  confirmed: "Booking confirmed",
  completed: "Booking marked as completed",
  no_show: "Booking marked as a no-show",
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

export default function BookingDetailModal({ booking, onClose, onChanged }: BookingDetailModalProps) {
  const [updating, setUpdating] = useState<BookingStatus | null>(null);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [moving, setMoving] = useState(false);
  const { showToast } = useToast();
  const { salon } = useAdminSalon();
  const [sales, setSales] = useState<Sale[] | null>(null);
  const [paying, setPaying] = useState(false);
  const [receipt, setReceipt] = useState<Sale | null>(null);
  const canMove = salon !== null && salon.your_role !== "stylist";

  const bookingId = booking?.id;
  useEffect(() => {
    setSales(null);
    if (!bookingId || !canMove) return;
    let current = true;
    fetchBookingSales(bookingId)
      .then((found) => current && setSales(found))
      .catch(() => {}); // without it there is only no payment button
    return () => {
      current = false;
    };
  }, [bookingId, canMove]);
  const paid = sales?.some((sale) => !sale.cancelled) ?? false;
  const unpaid = sales !== null && sales.every((sale) => sale.cancelled);

  async function changeStatus(status: BookingStatus) {
    if (!booking) return;
    setUpdating(status);
    try {
      const updated = await updateBookingStatus(booking, status);
      onChanged(updated);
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
  const several = (booking?.services.length ?? 0) > 1;
  const isOpen = status === "pending" || status === "confirmed";
  const hasStarted = booking !== null && new Date(booking.scheduled_at) <= new Date();

  const change = (to: BookingStatus, label: string, Icon: typeof Clock3, variant: "primary" | "secondary" | "ghost" = "secondary") => (
    <Button variant={variant} onClick={() => changeStatus(to)} loading={updating === to} disabled={updating !== null}>
      <Icon className="h-4 w-4" aria-hidden /> {label}
    </Button>
  );

  // Offers only what the API allows: see STATUS_CHANGES in backend/app/booking_rules.py.
  const footer = booking && (
    <div className="flex w-full flex-wrap justify-end gap-2">
      {isOpen && (
        <>
          <Button variant="danger-ghost" className="mr-auto" onClick={() => setConfirmCancel(true)} disabled={updating !== null}>
            <XCircle className="h-4 w-4" aria-hidden /> Cancel booking
          </Button>
        </>
      )}
      {canMove && (isOpen || (status === "completed" && unpaid)) && (
        <Button variant="secondary" onClick={() => setMoving(true)} disabled={updating !== null}>
          <CalendarClock className="h-4 w-4" aria-hidden /> {isOpen ? "Move or change" : "Change services"}
        </Button>
      )}
      {unpaid && (status === "confirmed" || status === "completed") && (
        <Button variant={status === "completed" ? "primary" : "secondary"} onClick={() => setPaying(true)} disabled={updating !== null}>
          <Banknote className="h-4 w-4" aria-hidden /> Take payment
        </Button>
      )}
      {status === "cancelled" && change("pending", "Reopen as pending", RotateCcw, "ghost")}
      {(status === "completed" || status === "no_show") && change("confirmed", "Undo", RotateCcw, "ghost")}
      {(isOpen || status === "completed") && hasStarted && change("no_show", "No-show", UserX)}
      {(isOpen || status === "no_show") && hasStarted && change("completed", "Mark completed", CheckCheck, status === "confirmed" ? "primary" : "secondary")}
      {status === "pending" && change("confirmed", "Confirm booking", Check, "primary")}
    </div>
  );

  return (
    <>
      <Modal open={booking !== null && !confirmCancel && !moving && !paying && !receipt} onClose={onClose} title="Appointment" footer={footer}>
        {booking && (
          <div>
            <div className="flex items-center gap-4 rounded-md bg-surface/70 p-4">
              <Avatar name={booking.customer_name} size="lg" />
              <div className="min-w-0 flex-1">
                <p className="truncate font-serif text-2xl font-semibold leading-tight text-ink">{booking.customer_name}</p>
                {booking.client_record_id && (
                  <Link
                    href={`/admin/clients?client=${booking.client_record_id}`}
                    className="text-[13px] font-medium text-accent underline-offset-4 hover:underline"
                  >
                    View client history
                  </Link>
                )}
              </div>
              <StatusBadge status={booking.status} />
            </div>

            <dl className="mt-3 divide-y divide-hairline">
              <DetailRow icon={CalendarClock} label="When">
                <span className="font-medium">{formatDate(booking.scheduled_at, { weekday: "long", day: "numeric", month: "long" })}</span>
                <span className="ml-2 font-mono text-[13px] text-taupe">
                  {formatTime(booking.scheduled_at)}
                  –{formatTime(booking.ends_at)}
                </span>
              </DetailRow>
              <DetailRow icon={Scissors} label={several ? "Services" : "Service"}>
                {several && (
                  <ul className="mb-1.5 space-y-1.5">
                    {booking.services.map((part) => (
                      <li key={part.id}>
                        <span className="mr-2 font-mono text-[13px] text-taupe">{formatTime(part.starts_at)}</span>{part.service_name}
                        <span className="block text-[13px] text-taupe">{part.staff_name ?? "Any available stylist"}, {part.duration_minutes} min, {formatCurrency(part.price)}</span>
                      </li>
                    ))}
                  </ul>
                )}
                {several ? "Together" : booking.service_name}
                <span className="ml-2 text-taupe">
                  {booking.duration_minutes} min · {formatCurrency(booking.price)}
                </span>
              </DetailRow>
              {sales && sales.length > 0 && (
                <DetailRow icon={Banknote} label="Paid">
                  {sales.map((sale) => (
                    <button key={sale.id} type="button" onClick={() => setReceipt(sale)} className="mr-3 text-accent underline underline-offset-4">
                      {formatMoney(sale.owed > 0 || sale.written_off > 0 ? sale.paid : sale.total)}{sale.owed > 0 && `, ${formatMoney(sale.owed)} owed`}{sale.cancelled && sale.paid === 0 && ", undone"}{sale.refunded > 0 && `, ${formatMoney(sale.refunded)} refunded`} (receipt {sale.number})
                    </button>
                  ))}
                </DetailRow>
              )}
              {!several && (
                <DetailRow icon={UserRound} label="With">
                  {booking.staff_name ?? <span className="text-taupe">Any available stylist</span>}
                </DetailRow>
              )}
              <DetailRow icon={Hash} label="Reference">
                <span className="font-mono text-[13px]">{booking.reference}</span>
              </DetailRow>
              <DetailRow icon={Phone} label="Phone">
                <a href={`tel:${booking.customer_phone.replace(/\s+/g, "")}`} className="font-mono text-[13px] hover:text-accent">
                  {booking.customer_phone}
                </a>
              </DetailRow>
              {booking.customer_email && (
                <DetailRow icon={Mail} label="Email">
                  <a href={`mailto:${booking.customer_email}`} className="break-all hover:text-accent">
                    {booking.customer_email}
                  </a>
                </DetailRow>
              )}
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
      {booking && paying && (
        <TakePaymentModal
          booking={booking}
          onClose={() => setPaying(false)}
          onPaid={(sale) => {
            setPaying(false);
            setSales((all) => [sale, ...(all ?? [])]);
            setReceipt(sale);
            showToast("Payment recorded", "success");
          }}
        />
      )}
      {receipt && (
        <ReceiptModal
          sale={receipt}
          onClose={() => setReceipt(null)}
          onChanged={(changed) => {
            setReceipt(changed);
            setSales((all) => all?.map((sale) => (sale.id === changed.id ? changed : sale)) ?? null);
          }}
        />
      )}
      {booking && moving && (
        <ChangeBookingModal
          booking={booking}
          paid={paid}
          onClose={() => setMoving(false)}
          onChanged={(moved) => {
            setMoving(false);
            onChanged(moved);
            onClose();
          }}
        />
      )}
    </>
  );
}
