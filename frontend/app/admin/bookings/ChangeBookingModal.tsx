"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { AdminApiError, adminFetch } from "@/lib/adminApi";
import { AdminService, DashboardBooking, StaffMember, VisitChoice, changeSalonBooking, fetchSalonFreeTimes, menuKey } from "@/lib/adminData";
import { formatWhen } from "@/lib/salonTime";
import TimePicker from "@/components/TimePicker";
import Button from "@/components/ui/Button";
import Modal from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import VisitServices from "./VisitServices";

interface ChangeBookingModalProps {
  booking: DashboardBooking;
  paid: boolean;
  onClose: () => void;
  onChanged: (booking: DashboardBooking) => void;
}

const same = (a: VisitChoice[], b: VisitChoice[]) =>
  a.length === b.length && a.every((choice, i) => choice.key === b[i].key && choice.staff_id === b[i].staff_id);

/** Another time, other stylists or other services, before the visit or on the day. */
export default function ChangeBookingModal({ booking, paid, onClose, onChanged }: ChangeBookingModalProps) {
  const { showToast } = useToast();
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [services, setServices] = useState<AdminService[] | null>(null);
  const [before] = useState<VisitChoice[]>(() =>
    booking.services.map((row, key) => ({ key, id: row.id, service_id: row.service_id, staff_id: row.staff_id ?? "" }))
  );
  const [choices, setChoices] = useState(before);
  const [time, setTime] = useState("");
  const [reload, setReload] = useState(0);
  const [saving, setSaving] = useState(false);
  const [started] = useState(() => new Date(booking.scheduled_at) <= new Date());

  useEffect(() => {
    Promise.all([adminFetch<StaffMember[]>("/dashboard/staff"), adminFetch<AdminService[]>("/dashboard/services")])
      .then(([team, menu]) => {
        setStaff(team);
        setServices(menu);
      })
      .catch(() => showToast("Couldn't load your team and services. Close this and try again.", "error"));
  }, [showToast]);

  const complete = choices.every((choice) => choice.service_id);
  const loadTimes = useCallback(
    (from: string, days: number) => fetchSalonFreeTimes(choices, from, days, booking.id),
    [choices, booking.id]
  );

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      const changed = await changeSalonBooking(booking.id, time || booking.scheduled_at, choices);
      const done = time ? "Booking moved." : "Booking changed.";
      if (changed.overlaps) showToast(`${done} A stylist now has two bookings at the same time: check the calendar.`, "error");
      else if (new Date(changed.scheduled_at) <= new Date()) showToast(done, "success");
      else showToast(changed.email_sent ? `${done} We're emailing the client.` : `${done} Please tell the client: no email was sent.`, "success");
      onChanged(changed);
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't change the booking. Try again.", "error");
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
      title="Move or change booking"
      description={`${booking.customer_name}, ${booking.service_name}, now ${formatWhen(booking.scheduled_at)}`}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={saving}>Keep as it is</Button>
          <Button type="submit" form="change-booking" loading={saving} disabled={!time && same(choices, before)}>
            {time ? `Move to ${formatWhen(time)}` : "Save changes"}
          </Button>
        </>
      }
    >
      <form id="change-booking" className="space-y-5" onSubmit={save}>
        <VisitServices
          choices={choices}
          onChange={(next) => { setChoices(next); setTime(""); }}
          services={services}
          staff={staff}
          booked={booking.services}
          started={started && !time}
          paid={paid}
        />
        <p className="text-sm text-taupe">
          {started ? "This visit has started, so the calendar doesn't limit what you record here." : "The time stays the same unless you choose another one."}
        </p>
        {booking.status !== "completed" && complete && (
          <TimePicker
            key={`${choices.map((c) => `${c.id ?? menuKey(c.service_id, c.option_id)}:${c.staff_id}`).join("|")}|${reload}`}
            loadTimes={loadTimes}
            value={time}
            onChange={setTime}
          />
        )}
      </form>
    </Modal>
  );
}
