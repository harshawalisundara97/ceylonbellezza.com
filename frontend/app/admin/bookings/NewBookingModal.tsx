"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { AdminApiError, adminFetch } from "@/lib/adminApi";
import { AdminService, DashboardBooking, StaffMember, createSalonBooking, fetchSalonFreeTimes } from "@/lib/adminData";
import { formatCurrency } from "@/lib/format";
import TimePicker from "@/components/TimePicker";
import Button from "@/components/ui/Button";
import Field from "@/components/ui/Field";
import Input, { controlClasses } from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";
import StylistSelect from "./StylistSelect";

interface NewBookingModalProps {
  staff: StaffMember[];
  onClose: () => void;
  onCreated: (booking: DashboardBooking) => void;
}

const EMPTY = { service_id: "", staff_id: "", scheduled_at: "", customer_name: "", customer_phone: "", customer_email: "", gender: "" };

/** For clients who phone or walk in. */
export default function NewBookingModal({ staff, onClose, onCreated }: NewBookingModalProps) {
  const { showToast } = useToast();
  const [services, setServices] = useState<AdminService[] | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [reload, setReload] = useState(0);
  const [saving, setSaving] = useState(false);
  const { service_id: serviceId, staff_id: staffId } = form;

  useEffect(() => {
    adminFetch<AdminService[]>("/dashboard/services")
      .then((all) => setServices(all.filter((s) => !s.archived)))
      .catch(() => showToast("Couldn't load your services. Close this and try again.", "error"));
  }, [showToast]);

  const loadTimes = useCallback(
    (from: string, days: number) => fetchSalonFreeTimes({ serviceId, staffId }, from, days),
    [serviceId, staffId]
  );

  async function save(event: FormEvent) {
    event.preventDefault();
    if (!form.scheduled_at) {
      showToast("Choose a time first.", "error");
      return;
    }
    setSaving(true);
    try {
      const booking = await createSalonBooking({ ...form, staff_id: staffId || null });
      showToast(booking.email_sent ? "Booking added. We're emailing the client." : "Booking added", "success");
      onCreated(booking);
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't add the booking. Try again.", "error");
      if (err instanceof AdminApiError && err.status === 409) {
        setForm((f) => ({ ...f, scheduled_at: "" }));
        setReload((n) => n + 1);
      }
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal
      open
      onClose={onClose}
      size="lg"
      title="New booking"
      description="For someone who phoned or walked in. It is confirmed straight away."
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={saving}>Close</Button>
          <Button type="submit" form="new-booking" loading={saving}>Add booking</Button>
        </>
      }
    >
      <form id="new-booking" onSubmit={save} className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Service" htmlFor="booking-service">
            <select
              id="booking-service"
              required
              className={cn(controlClasses, "h-10")}
              value={serviceId}
              onChange={(e) => setForm({ ...form, service_id: e.target.value, staff_id: "", scheduled_at: "" })}
            >
              <option value="" disabled>{services?.length === 0 ? "Add a service first" : "Choose a service"}</option>
              {services?.map((s) => (
                <option key={s.id} value={s.id}>{s.name}, {s.duration_minutes} min, {formatCurrency(s.price)}</option>
              ))}
            </select>
          </Field>
          <StylistSelect staff={staff} serviceId={serviceId} value={staffId} onChange={(id) => setForm({ ...form, staff_id: id, scheduled_at: "" })} />
        </div>
        {serviceId && (
          <TimePicker
            key={`${serviceId}|${staffId}|${reload}`}
            loadTimes={loadTimes}
            value={form.scheduled_at}
            onChange={(startsAt) => setForm((f) => ({ ...f, scheduled_at: startsAt }))}
          />
        )}
        <div className="grid gap-4 border-t border-hairline pt-5 sm:grid-cols-2">
          <Field label="Client's name" htmlFor="booking-name">
            <Input id="booking-name" required maxLength={150} value={form.customer_name} onChange={(e) => setForm({ ...form, customer_name: e.target.value })} />
          </Field>
          <Field label="Phone" htmlFor="booking-phone">
            <Input id="booking-phone" required type="tel" value={form.customer_phone} onChange={(e) => setForm({ ...form, customer_phone: e.target.value })} />
          </Field>
          <Field label="Email" htmlFor="booking-email" optional hint="With an email, the client gets the details and a link to change them.">
            <Input id="booking-email" type="email" value={form.customer_email} onChange={(e) => setForm({ ...form, customer_email: e.target.value })} />
          </Field>
          <Field label="The appointment is for" htmlFor="booking-gender">
            <select id="booking-gender" required className={cn(controlClasses, "h-10")} value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })}>
              <option value="" disabled>Choose</option>
              <option value="female">Woman</option>
              <option value="male">Man</option>
              <option value="child">Child</option>
              <option value="other">Other</option>
            </select>
          </Field>
        </div>
      </form>
    </Modal>
  );
}
