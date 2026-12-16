"use client";

import Input from "@/components/ui/Input";
import Dropdown from "@/components/ui/Dropdown";
import Field from "@/components/ui/Field";

export interface SalonDetails {
  slug: string;
  name: string;
  category: string;
  address: string;
  city: string;
  latitude: string;
  longitude: string;
}

export const EMPTY_SALON_DETAILS: SalonDetails = { slug: "", name: "", category: "unisex", address: "", city: "", latitude: "", longitude: "" };

export function slugify(value: string): string {
  return value
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 60);
}

export function salonDetailsPayload(d: SalonDetails) {
  return {
    slug: d.slug.trim(),
    name: d.name.trim(),
    category: d.category,
    address: d.address.trim(),
    city: d.city.trim(),
    latitude: d.latitude ? Number(d.latitude) : null,
    longitude: d.longitude ? Number(d.longitude) : null,
  };
}

interface Props {
  value: SalonDetails;
  onChange: (next: SalonDetails) => void;
  /** Keep slug in sync with name until the slug is edited by hand. */
  slugTouched: boolean;
  onSlugTouched: () => void;
  idPrefix: string;
}

export default function SalonDetailsFields({ value, onChange, slugTouched, onSlugTouched, idPrefix }: Props) {
  const set = (patch: Partial<SalonDetails>) => onChange({ ...value, ...patch });
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <Field label="Salon name" htmlFor={`${idPrefix}-name`} className="sm:col-span-2">
        <Input
          id={`${idPrefix}-name`}
          required
          value={value.name}
          onChange={(e) => set({ name: e.target.value, ...(slugTouched ? {} : { slug: slugify(e.target.value) }) })}
          placeholder="e.g. Serendib Beauty Kandy"
        />
      </Field>
      <Field label="Page address" htmlFor={`${idPrefix}-slug`} hint={<span className="font-mono">/salons/{value.slug || "your-salon"}</span>}>
        <Input
          id={`${idPrefix}-slug`}
          required
          pattern="[a-z0-9]+(-[a-z0-9]+)*"
          title="Lowercase letters, numbers and hyphens"
          value={value.slug}
          onChange={(e) => {
            onSlugTouched();
            set({ slug: slugify(e.target.value) });
          }}
          className="font-mono text-[13px]"
        />
      </Field>
      <Field label="Category" htmlFor={`${idPrefix}-category`}>
        <Dropdown id={`${idPrefix}-category`} value={value.category} onChange={(e) => set({ category: e.target.value })}>
          <option value="unisex">Unisex</option>
          <option value="womens">Women&rsquo;s</option>
          <option value="mens">Men&rsquo;s</option>
        </Dropdown>
      </Field>
      <Field label="Street address" htmlFor={`${idPrefix}-address`}>
        <Input id={`${idPrefix}-address`} required value={value.address} onChange={(e) => set({ address: e.target.value })} placeholder="12 Galle Road" />
      </Field>
      <Field label="City" htmlFor={`${idPrefix}-city`}>
        <Input id={`${idPrefix}-city`} required value={value.city} onChange={(e) => set({ city: e.target.value })} placeholder="Colombo" />
      </Field>
      <Field label="Latitude" htmlFor={`${idPrefix}-lat`} optional>
        <Input id={`${idPrefix}-lat`} type="number" step="any" min={-90} max={90} value={value.latitude} onChange={(e) => set({ latitude: e.target.value })} placeholder="6.9271" className="font-mono text-[13px]" />
      </Field>
      <Field label="Longitude" htmlFor={`${idPrefix}-lng`} optional hint="Leave both blank to look the address up automatically, if map lookup is configured.">
        <Input id={`${idPrefix}-lng`} type="number" step="any" min={-180} max={180} value={value.longitude} onChange={(e) => set({ longitude: e.target.value })} placeholder="79.8612" className="font-mono text-[13px]" />
      </Field>
    </div>
  );
}
