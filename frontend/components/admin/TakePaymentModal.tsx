"use client";

import { FormEvent, useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import type { DashboardBooking } from "@/lib/adminData";
import { formatMoney } from "@/lib/format";
import { BookingOffers, fetchBookingOffers, longDay } from "@/lib/offers";
import { fetchProducts, fromCents, METHODS, PaymentMethod, Product, recordSale, Sale, toCents } from "@/lib/sales";
import Button from "@/components/ui/Button";
import Dropdown from "@/components/ui/Dropdown";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";

interface TakePaymentModalProps {
  /** Left out to sell products only. */
  booking?: DashboardBooking;
  onClose: () => void;
  onPaid: (sale: Sale) => void;
}

export default function TakePaymentModal({ booking, onClose, onPaid }: TakePaymentModalProps) {
  const [requestId] = useState(() => crypto.randomUUID());
  const [products, setProducts] = useState<Product[]>([]);
  const [chosen, setChosen] = useState<{ product: Product; quantity: string }[]>([]);
  const [customer, setCustomer] = useState("");
  const [extras, setExtras] = useState<{ name: string; price: string }[]>([]);
  const [discountKind, setDiscountKind] = useState<"amount" | "percent">("amount");
  const [discount, setDiscount] = useState("");
  const [reason, setReason] = useState("");
  const [offers, setOffers] = useState<BookingOffers | null>(null);
  const [offer, setOffer] = useState("");
  const [method, setMethod] = useState<PaymentMethod>("cash");
  // Paid in two ways: this much the second way, the rest the first.
  const [split, setSplit] = useState<{ method: PaymentMethod; amount: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetchProducts()
      .then((all) => setProducts(all.filter((product) => !product.archived)))
      .catch(() => setError("Your products couldn't be loaded. Close this and try again."));
  }, []);
  const bookingId = booking?.id;
  useEffect(() => {
    if (!bookingId) return;
    fetchBookingOffers(bookingId)
      .then(setOffers)
      .catch(() => setError("Promotions and packages couldn't be loaded. Close this and try again to use one."));
  }, [bookingId]);
  const promotion = offers?.promotions.find((p) => p.id === offer);
  const usedPackage = offers?.packages.find((p) => p.id === offer);
  const quantities = chosen.map((item) => (/^\d{1,4}$/.test(item.quantity) ? Number(item.quantity) : 0));
  const productCents = chosen.reduce((sum, item, i) => sum + Math.round(item.product.price * 100) * quantities[i], 0);
  const available = products.filter((product) => product.stock > 0 && !chosen.some((item) => item.product.id === product.id));

  const extraCents = extras.map((extra) => toCents(extra.price));
  const subtotal = Math.round((booking?.price ?? 0) * 100) + productCents + extraCents.reduce<number>((sum, cents) => sum + (cents ?? 0), 0);
  const percent = /^\d{1,3}$/.test(discount.trim()) ? Number(discount) : null;
  // Rounded the way the API does it.
  const offCents = promotion ? Math.round(promotion.discount * 100) : usedPackage ? Math.round((booking?.price ?? 0) * 100) : null;
  const discountCents = offCents !== null ? offCents : !discount.trim() ? 0 : discountKind === "amount" ? toCents(discount) : percent === null ? null : Math.round((subtotal * percent) / 100);
  const total = subtotal - (discountCents ?? 0);
  const splitCents = split ? toCents(split.amount) : 0;

  function problem(): string | null {
    if (!booking && chosen.length === 0) return "Choose a product.";
    for (let i = 0; i < chosen.length; i++) {
      const { product } = chosen[i];
      if (quantities[i] < 1 || quantities[i] > product.stock) return `Enter how many of ${product.name}, up to ${product.stock}.`;
    }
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
          request_id: requestId,
          booking_id: booking?.id,
          customer_name: customer,
          products: chosen.map((item, i) => ({ product_id: item.product.id, quantity: quantities[i] })),
          extras: extras.map((extra, i) => ({ name: extra.name, price: fromCents(extraCents[i] ?? 0) })),
          ...(offCents !== null ? { promotion_id: promotion?.id, used_package_id: usedPackage?.id } : discountKind === "amount" ? { discount_amount: fromCents(discountCents ?? 0) } : { discount_percent: percent ?? 0 }),
          discount_reason: offCents !== null ? "" : reason,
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
      title={booking ? "Take payment" : "Sell products"}
      description={booking && `${booking.customer_name}, ${booking.service_name}`}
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
          {booking && <p className="flex justify-between gap-4 font-medium text-ink"><span>{booking.service_name}</span><span className="tabular">{formatMoney(booking.price)}</span></p>}
          {chosen.map((item, i) => (
            <div key={item.product.id} className="grid grid-cols-[1fr_7rem_auto] items-center gap-2">
              <span className="min-w-0 break-words text-ink">{item.product.name} <span className="text-taupe">{formatMoney(item.product.price)} each, {item.product.stock} in stock</span></span>
              <Input aria-label={`How many of ${item.product.name}`} inputMode="numeric" value={item.quantity} onChange={(e) => setChosen((all) => all.map((other, j) => (j === i ? { ...other, quantity: e.target.value } : other)))} />
              <Button type="button" variant="ghost" size="icon" aria-label={`Remove ${item.product.name}`} onClick={() => setChosen((all) => all.filter((_, j) => j !== i))}>
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
          ))}
          {available.length > 0 && (
            <Dropdown
              aria-label="Add a product"
              value=""
              onChange={(e) => {
                const product = available.find((p) => p.id === e.target.value);
                if (product) setChosen((all) => [...all, { product, quantity: "1" }]);
              }}
            >
              <option value="">Add a product</option>
              {available.map((product) => <option key={product.id} value={product.id}>{product.name}, {formatMoney(product.price)}</option>)}
            </Dropdown>
          )}
          {extras.map((extra, i) => (
            <div key={i} className="grid grid-cols-[1fr_7rem_auto] gap-2">
              <Input aria-label={`Extra ${i + 1}`} placeholder="Such as long hair" required maxLength={150} value={extra.name} onChange={(e) => setExtra(i, { name: e.target.value })} />
              <Input aria-label={`Price of extra ${i + 1}`} placeholder="Rs." inputMode="decimal" required value={extra.price} onChange={(e) => setExtra(i, { price: e.target.value })} />
              <Button type="button" variant="ghost" size="icon" aria-label={`Remove extra ${i + 1}`} onClick={() => setExtras((all) => all.filter((_, j) => j !== i))}>
                <Trash2 className="h-4 w-4" />
              </Button>
            </div>
          ))}
          {booking && extras.length < 20 && (
            <Button type="button" variant="ghost" size="sm" onClick={() => setExtras((all) => [...all, { name: "", price: "" }])}>
              <Plus className="h-3.5 w-3.5" aria-hidden /> Add an extra
            </Button>
          )}
        </div>
        {!booking && (
          <Field label="Client" htmlFor="sale-client" optional>
            <Input id="sale-client" maxLength={150} value={customer} onChange={(e) => setCustomer(e.target.value)} />
          </Field>
        )}
        {offers && offers.promotions.length + offers.packages.length > 0 && (
          <Field label="Promotion or package" htmlFor="offer" optional hint={usedPackage && "The stylist earns no commission on a visit paid with a package."}>
            <Dropdown id="offer" value={offer} onChange={(e) => setOffer(e.target.value)}>
              <option value="">None</option>
              {offers.packages.map((p) => <option key={p.id} value={p.id}>{p.name}, {p.left} of {p.visits} visits left, until {longDay(p.last_day)}</option>)}
              {offers.promotions.map((p) => <option key={p.id} value={p.id}>{p.name}, {formatMoney(p.discount)} off</option>)}
            </Dropdown>
          </Field>
        )}
        {offCents !== null && <p className="flex justify-between gap-4 text-sm text-ink"><span>{(promotion ?? usedPackage)?.name}</span><span className="tabular">− {formatMoney(offCents / 100)}</span></p>}
        {offCents === null && <div className="grid gap-4 sm:grid-cols-2">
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
        </div>}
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
