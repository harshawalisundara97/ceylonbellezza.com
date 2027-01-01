"use client";

import { useCallback, useEffect, useState } from "react";
import { AdminApiError, adminFetch } from "@/lib/adminApi";
import { DashboardBooking, StaffMember, fetchSalonFreeTimes, moveSalonBooking } from "@/lib/adminData";
import { formatWhen } from "@/lib/salonTime";
import TimePicker from "@/components/TimePicker";
import Button from "@/components/ui/Button";
import Modal from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import StylistSelect from "./StylistSelect";

interface MoveBookingModalProps {
  booking: DashboardBooking;
  onClose: () => void;
  onMoved: (booking: DashboardBooking) => void;
}

export default function MoveBookingModal({ booking, onClose, onMoved }: MoveBookingModalProps) {
  const { showToast } = useToast();
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [staffId, setStaffId] = useState(booking.staff_id ?? "");
  const [time, setTime] = useState("");
  const [reload, setReload] = useState(0);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    adminFetch<StaffMember[]>("/dashboard/staff")
      .then(setStaff)
      .catch(() => showToast("Couldn't load your team. Close this and try again.", "error"));
  }, [showToast]);

  const loadTimes = useCallback(
    (from: string, days: number) => fetchSalonFreeTimes({ serviceId: booking.service_id, staffId, bookingId: booking.id }, from, days),
    [booking.service_id, booking.id, staffId]
  );

  async function save() {
    setSaving(true);
    try {
      const moved = await moveSalonBooking(booking.id, time, staffId);
      showToast(moved.email_sent ? "Booking moved. We're emailing the client." : "Booking moved. Please tell the client: no email was sent.", "success");
      onMoved(moved);
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't move the booking. Try again.", "error");
      setTime("");
      setReload((n) => n + 1);
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title="Move booking"
      description={`${booking.customer_name}, ${booking.service_name}, now ${formatWhen(booking.scheduled_at)}`}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={saving}>Keep as it is</Button>
          <Button onClick={save} loading={saving} disabled={!time}>{time ? `Move to ${formatWhen(time)}` : "Choose a time"}</Button>
        </>
      }
    >
      <div className="space-y-5">
        <StylistSelect staff={staff} serviceId={booking.service_id} value={staffId} onChange={(id) => { setStaffId(id); setTime(""); }} />
        <TimePicker key={`${staffId}|${reload}`} loadTimes={loadTimes} value={time} onChange={setTime} />
      </div>
    </Modal>
  );
}
