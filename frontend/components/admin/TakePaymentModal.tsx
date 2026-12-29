"use client";

import { FormEvent, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import type { DashboardBooking } from "@/lib/adminData";
import { formatMoney } from "@/lib/format";
import { fromCents, METHODS, PaymentMethod, recordSale, Sale, toCents } from "@/lib/sales";
import Button from "@/components/ui/Button";
import Dropdown from "@/components/ui/Dropdown";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";

interface TakePaymentModalProps {
  booking: DashboardBooking;
  onClose: () => void;
  onPaid: (sale: Sale) => void;
}

export default function TakePaymentModal({ booking, onClose, onPaid }: TakePaymentModalProps) {
  const [extras, setExtras] = useState<{ name: string; price: string }[]>([]);
  const [discountKind, setDiscountKind] = useState<"amount" | "percent">("amount");
  const [discount, setDiscount] = useState("");
  const [reason, setReason] = useState("");
  const [method, setMethod] = useState<PaymentMethod>("cash");
  // Paid in two ways: this much the second way, the rest the first.
  const [split, setSplit] = useState<{ method: PaymentMethod; amount: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const extraCents = extras.map((extra) => toCents(extra.price));
  const subtotal = Math.round(booking.price * 100) + extraCents.reduce<number>((sum, cents) => sum + (cents ?? 0), 0);
  const percent = /^\d{1,3}$/.test(discount.trim()) ? Number(discount) : null;
  // Rounded the way the API does it.
  const discountCents = !discount.trim() ? 0 : discountKind === "amount" ? toCents(discount) : percent === null ? null : Math.round((subtotal * percent) / 100);
  const total = subtotal - (discountCents ?? 0);
  const splitCents = split ? toCents(split.amount) : 0;

  function problem(): string | null {
    if (extraCents.some((cents) => cents === null)) return "Enter a price for each extra.";
    if (discountCents === null || total < 0) return "Check the discount.";
    if (split && (!splitCents || splitCents >= total)) return "The second payment must be more than nothing and less than the total.";
    return null;
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const wrong = problem();
    setError(wrong);
    if (wrong) return;
    setBusy(true);
    const payments = [{ method, cents: total - (splitCents ?? 0) }, ...(split ? [{ method: split.method, cents: splitCents ?? 0 }] : [])];
    try {
      onPaid(
        await recordSale({
          booking_id: booking.id,
          extras: extras.map((extra, i) => ({ name: extra.name, price: fromCents(extraCents[i] ?? 0) })),
          ...(discountKind === "amount" ? { discount_amount: fromCents(discountCents ?? 0) } : { discount_percent: percent ?? 0 }),
          discount_reason: reason,
          payments: payments.filter((p) => p.cents > 0).map((p) => ({ method: p.method, amount: fromCents(p.cents) })),
        })
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "That didn't work. Try again.");
      setBusy(false);
    }
  }

  const setExtra = (index: number, change: Partial<{ name: string; price: string }>) =>
    setExtras((all) => all.map((extra, i) => (i === index ? { ...extra, ...change } : extra)));
  const methodOptions = METHODS.map((m) => <option key={m.value} value={m.value}>{m.label}</option>);

  return (
    <Modal
      open
      onClose={onClose}
      title="Take payment"
      description={`${booking.customer_name}, ${booking.service_name}`}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={busy}>Back</Button>
          <Button type="submit" form="payment-form" loading={busy}>Record {formatMoney(Math.max(0, total) / 100)}</Button>
        </>
      }
    >
      <form id="payment-form" className="space-y-5" onSubmit={submit}>
        {error && <p className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{error}</p>}
        <div className="space-y-2 text-sm">
          <p className="flex justify-between gap-4 font-medium text-ink"><span>{booking.service_name}</span><span className="tabular">{formatMoney(booking.price)}</span></p>
          {extras.map((extra, i) => (
            <div key={i} className="grid grid-cols-[1fr_7rem_auto] gap-2">
              <Input aria-label={`Extra ${i + 1}`} placeholder="Such as long hair" required maxLength={150} value={extra.name} onChange={(e) => setExtra(i, { name: e.target.value })} />
              <Input aria-label={`Price of extra ${i + 1}`} placeholder="Rs." inputMode="decimal" required value={extra.price} onChange={(e) => setExtra(i, { price: e.target.value })} />
              <Button type="button" variant="ghost" size="icon" aria-label={`Remove extra ${i + 1}`} onClick={() => setExtras((all) => all.filter((_, j) => j !== i))}>
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
          ))}
          {extras.length < 20 && (
            <Button type="button" variant="ghost" size="sm" onClick={() => setExtras((all) => [...all, { name: "", price: "" }])}>
              <Plus className="h-3.5 w-3.5" aria-hidden /> Add an extra
            </Button>
          )}
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Discount" htmlFor="discount" optional>
            <div className="grid grid-cols-[1fr_5rem] gap-2">
              <Input id="discount" inputMode="decimal" value={discount} onChange={(e) => setDiscount(e.target.value)} />
              <Dropdown aria-label="Discount in" value={discountKind} onChange={(e) => setDiscountKind(e.target.value as "amount" | "percent")}>
                <option value="amount">Rs.</option>
                <option value="percent">%</option>
              </Dropdown>
            </div>
          </Field>
          <Field label="Reason for the discount" htmlFor="discount-reason" optional>
            <Input id="discount-reason" maxLength={100} value={reason} onChange={(e) => setReason(e.target.value)} />
          </Field>
        </div>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Paid by" htmlFor="payment-method">
            <Dropdown id="payment-method" value={method} onChange={(e) => setMethod(e.target.value as PaymentMethod)}>{methodOptions}</Dropdown>
          </Field>
          {split && (
            <Field label="And by" htmlFor="split-method">
              <div className="grid grid-cols-[1fr_7rem] gap-2">
                <Dropdown id="split-method" value={split.method} onChange={(e) => setSplit({ ...split, method: e.target.value as PaymentMethod })}>{methodOptions}</Dropdown>
                <Input aria-label="Amount of the second payment" placeholder="Rs." inputMode="decimal" required value={split.amount} onChange={(e) => setSplit({ ...split, amount: e.target.value })} />
              </div>
            </Field>
          )}
        </div>
        <Button type="button" variant="ghost" size="sm" onClick={() => setSplit(split ? null : { method: method === "cash" ? "card" : "cash", amount: "" })}>
          {split ? "Paid in one way" : "Paid in two ways"}
        </Button>
        <p className="flex justify-between border-t border-line pt-4 font-serif text-2xl font-semibold text-ink" aria-live="polite">
          <span>Total</span><span className="tabular">{formatMoney(Math.max(0, total) / 100)}</span>
        </p>
      </form>
    </Modal>
  );
}
