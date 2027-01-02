"use client";

import { FormEvent, useState } from "react";
import { adminFetch, adminFile, AdminApiError } from "@/lib/adminApi";
import type { SalonProfile } from "@/lib/adminData";
import { saveFile } from "@/lib/saveFile";
import { useAdminSalon } from "@/components/admin/AdminSalonContext";
import BookingRulesForm from "@/components/admin/BookingRulesForm";
import TaxForm from "@/components/admin/TaxForm";
import Button from "@/components/ui/Button";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import SmartImage from "@/components/ui/SmartImage";
import { useToast } from "@/components/ui/Toast";

function ProfileForm({ salon, onSaved }: { salon: SalonProfile; onSaved: (salon: SalonProfile) => void }) {
  const { showToast } = useToast();
  const [form, setForm] = useState(salon);
  const [saving, setSaving] = useState(false);
  const field = (key: "name" | "address" | "city" | "phone" | "cover_image") => ({
    value: form[key],
    onChange: (e: { target: { value: string } }) => setForm({ ...form, [key]: e.target.value }),
  });

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      const { name, address, city, phone, cover_image } = form;
      const saved = await adminFetch<SalonProfile>("/dashboard/salon", {
        method: "PUT",
        body: JSON.stringify({ name, address, city, phone: phone.trim(), cover_image: cover_image.trim() }),
      });
      setForm(saved);
      onSaved(saved);
      showToast("Salon profile saved", "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't save. Try again.", "error");
    } finally {
      setSaving(false);
    }
  }

  return (
    <form onSubmit={save} className="max-w-2xl space-y-4 rounded-lg border border-line/80 bg-card p-5 shadow-xs sm:p-7">
      <Field label="Salon name" htmlFor="profile-name">
        <Input id="profile-name" required maxLength={200} {...field("name")} />
      </Field>
      <div className="grid gap-4 sm:grid-cols-[2fr_1fr]">
        <Field label="Address" htmlFor="profile-address">
          <Input id="profile-address" required maxLength={300} {...field("address")} />
        </Field>
        <Field label="City" htmlFor="profile-city">
          <Input id="profile-city" required maxLength={100} {...field("city")} />
        </Field>
      </div>
      <Field label="Phone" htmlFor="profile-phone" optional hint="Clients can tap it to call you.">
        <Input id="profile-phone" type="tel" {...field("phone")} />
      </Field>
      <Field label="Cover photo link" htmlFor="profile-cover" optional hint="A link that starts with https://. A wide photo of your salon works best.">
        <Input id="profile-cover" maxLength={500} placeholder="https://…" {...field("cover_image")} />
      </Field>
      {form.cover_image && (
        <div className="relative aspect-[16/7] overflow-hidden rounded-md">
          <SmartImage key={form.cover_image} src={form.cover_image} alt="Your cover photo" className="h-full w-full object-cover" />
        </div>
      )}
      <Field label="Web address" htmlFor="profile-slug" hint="It stays the same, so links you have shared keep working.">
        <Input id="profile-slug" disabled value={`/salons/${salon.slug}`} />
      </Field>
      <Button type="submit" loading={saving}>Save profile</Button>
    </form>
  );
}

function SalonCopy({ slug }: { slug: string }) {
  const { showToast } = useToast();
  const [busy, setBusy] = useState(false);

  async function save() {
    setBusy(true);
    try {
      saveFile(await adminFile("/dashboard/salon/export"), `${slug}.zip`);
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't make the file. Try again.", "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="max-w-2xl rounded-lg border border-line/80 bg-card p-5 shadow-xs sm:p-7">
      <h2 className="text-[15px] font-semibold text-ink">A copy of your salon&rsquo;s data</h2>
      <p className="mt-1 text-sm text-taupe">
        Spreadsheets of your bookings, clients, sales, team and everything else, in one zip file. It has your clients&rsquo; contact details, so keep it
        somewhere safe. To close your salon and have it all deleted, contact Ceylon Bellezza.
      </p>
      <Button variant="secondary" className="mt-4" loading={busy} onClick={save}>Download everything</Button>
    </section>
  );
}

export default function SalonProfilePage() {
  const { salon, setSalon } = useAdminSalon();
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Your salon" title="Salon profile" description="How clients find and reach you. Changes go live as soon as you save." />
      {salon ? <ProfileForm key={salon.slug} salon={salon} onSaved={setSalon} /> : <Skeleton className="h-96 max-w-2xl rounded-lg" />}
      {salon && <BookingRulesForm />}
      {salon?.your_role === "owner" && <TaxForm />}
      {salon?.your_role === "owner" && <SalonCopy slug={salon.slug} />}
    </div>
  );
}
