"use client";

import { addDays, startOfDay, toIsoDate } from "@/lib/salonTime";
import Button from "@/components/ui/Button";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";

/** Days in Sri Lanka, as yyyy-mm-dd, both included. */
export interface Period {
  from: string;
  to: string;
}

const today = () => toIsoDate(startOfDay(new Date()));

export const lastDays = (days: number): Period => ({ from: toIsoDate(addDays(startOfDay(new Date()), 1 - days)), to: today() });
export const thisMonth = (): Period => ({ from: `${today().slice(0, 8)}01`, to: today() });
export const periodQuery = ({ from, to }: Period) => `from_date=${from}&to_date=${to}`;

export default function PeriodPicker({ value, onChange }: { value: Period; onChange: (period: Period) => void }) {
  return (
    <div className="flex flex-wrap items-end gap-3">
      <Field label="From" htmlFor="period-from">
        <Input id="period-from" type="date" value={value.from} max={value.to} onChange={(e) => e.target.value && onChange({ ...value, from: e.target.value })} />
      </Field>
      <Field label="To" htmlFor="period-to">
        <Input id="period-to" type="date" value={value.to} min={value.from} onChange={(e) => e.target.value && onChange({ ...value, to: e.target.value })} />
      </Field>
      <Button variant="ghost" onClick={() => onChange(lastDays(1))}>Today</Button>
      <Button variant="ghost" onClick={() => onChange(lastDays(7))}>Last 7 days</Button>
      <Button variant="ghost" onClick={() => onChange(thisMonth())}>This month</Button>
    </div>
  );
}
