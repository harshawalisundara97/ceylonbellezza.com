"use client";

import { FormEvent, useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { adminFetch } from "@/lib/adminApi";
import { AdminService, DashboardBooking, MenuItem, StaffMember, menuItems } from "@/lib/adminData";
import type { ClientItem } from "@/lib/clientRecords";
import { formatMoney } from "@/lib/format";
import { BookingOffers, fetchBookingOffers, longDay } from "@/lib/offers";
import { fetchProducts, fromCents, METHODS, PaymentMethod, Product, recordSale, Sale, toCents } from "@/lib/sales";
import ClientPicker from "@/components/admin/ClientPicker";
import Button from "@/components/ui/Button";
import Dropdown from "@/components/ui/Dropdown";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";

interface ChosenService {
  key: number;
  sold: MenuItem;
  staffId: string;
  extras: { name: string; price: string }[];
}

interface TakePaymentModalProps {
  /** Left out for someone who walked in. */
  booking?: DashboardBooking;
  onClose: () => void;
  onPaid: (sale: Sale) => void;
}

export default function TakePaymentModal({ booking, onClose, onPaid }: TakePaymentModalProps) {
  const [requestId] = useState(() => crypto.randomUUID());
  const [products, setProducts] = useState<Product[]>([]);
  const [chosen, setChosen] = useState<{ product: Product; quantity: string }[]>([]);
  const [menu, setMenu] = useState<MenuItem[]>([]);
  const [team, setTeam] = useState<StaffMember[]>([]);
  const [done, setDone] = useState<ChosenService[]>([]);
  const [customer, setCustomer] = useState("");
  const [extras, setExtras] = useState<{ name: string; price: string; booked_service_id?: string }[]>([]);
  const [discountKind, setDiscountKind] = useState<"amount" | "percent">("amount");
  const [discount, setDiscount] = useState("");
  const [reason, setReason] = useState("");
  const [offers, setOffers] = useState<BookingOffers | null>(null);
  const [offer, setOffer] = useState("");
  const [method, setMethod] = useState<PaymentMethod>("cash");
  // Paid in two ways: this much the second way, the rest the first.
  const [split, setSplit] = useState<{ method: PaymentMethod; amount: string } | null>(null);
  // The client pays the rest another day: this much now.
  const [now, setNow] = useState<string | null>(null);
  const [client, setClient] = useState<ClientItem | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetchProducts()
      .then((all) => setProducts(all.filter((product) => !product.archived)))
      .catch(() => setError("Your products couldn't be loaded. Close this and try again."));
  }, []);
  const bookingId = booking?.id;
  useEffect(() => {
    if (bookingId) return;
    Promise.all([adminFetch<AdminService[]>("/dashboard/services"), adminFetch<StaffMember[]>("/dashboard/staff")])
      .then(([services, staff]) => {
        setMenu(menuItems(services.sort((a, b) => a.name.localeCompare(b.name))));
        setTeam(staff.filter((member) => !member.archived));
      })
      .catch(() => setError("Your services couldn't be loaded. Close this and try again."));
  }, [bookingId]);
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

  const whoDoes = (service: AdminService) => team.filter((member) => member.service_ids.includes(service.id));
  const serviceCents = done.reduce((sum, item) => sum + Math.round(item.sold.price * 100) + item.extras.reduce((all, extra) => all + (toCents(extra.price) ?? 0), 0), 0);
  const extraCents = extras.map((extra) => toCents(extra.price));
  const subtotal = Math.round((booking?.price ?? 0) * 100) + serviceCents + productCents + extraCents.reduce<number>((sum, cents) => sum + (cents ?? 0), 0);
  const percent = /^\d{1,3}$/.test(discount.trim()) ? Number(discount) : null;
  // Rounded the way the API does it.
  const offCents = promotion ? Math.round(promotion.discount * 100) : usedPackage ? Math.round(usedPackage.discount * 100) : null;
  const discountCents = offCents !== null ? offCents : !discount.trim() ? 0 : discountKind === "amount" ? toCents(discount) : percent === null ? null : Math.round((subtotal * percent) / 100);
  const total = subtotal - (discountCents ?? 0);
  const nowCents = now === null ? null : toCents(now);
  const splitCents = split ? toCents(split.amount) : 0;

  function problem(): string | null {
    if (!booking && chosen.length === 0 && done.length === 0) return "Choose a service or a product.";
    for (const item of done) {
      if (!item.staffId && whoDoes(item.sold.service).length > 0) return `Choose who did ${item.sold.name}.`;
      if (item.extras.some((extra) => toCents(extra.price) === null)) return "Enter a price for each extra.";
    }
    for (let i = 0; i < chosen.length; i++) {
      const { product } = chosen[i];
      if (quantities[i] < 1 || quantities[i] > product.stock) return `Enter how many of ${product.name}, up to ${product.stock}.`;
    }
    if (extraCents.some((cents) => cents === null)) return "Enter a price for each extra.";
    if (discountCents === null || total < 0) return "Check the discount.";
    if (now !== null) {
      if (nowCents === null || nowCents >= total) return "Enter what is paid now: less than the total, or 0.";
      if (!booking && !client) return "Choose which client pays the rest later.";
    }
    if (split && (!splitCents || splitCents >= total)) return "The second payment must be more than nothing and less than the total.";
    return null;
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const wrong = problem();
    setError(wrong);
    if (wrong) return;
    setBusy(true);
    const payments = [{ method, cents: now !== null ? nowCents ?? 0 : total - (splitCents ?? 0) }, ...(split ? [{ method: split.method, cents: splitCents ?? 0 }] : [])];
    try {
      onPaid(
        await recordSale({
          request_id: requestId,
          booking_id: booking?.id,
          customer_name: customer,
          client_id: now !== null && !booking ? client?.id : undefined,
          rest_later: now !== null,
          services: done.map((item) => ({
            service_id: item.sold.service.id,
            option_id: item.sold.option_id,
            staff_id: item.staffId || null,
            extras: item.extras.map((extra) => ({ name: extra.name, price: fromCents(toCents(extra.price) ?? 0) })),
          })),
          products: chosen.map((item, i) => ({ product_id: item.product.id, quantity: quantities[i] })),
          extras: extras.map((extra, i) => ({ ...extra, price: fromCents(extraCents[i] ?? 0) })),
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

  const setExtra = (index: number, change: Partial<(typeof extras)[number]>) =>
    setExtras((all) => all.map((extra, i) => (i === index ? { ...extra, ...change } : extra)));
  const setService = (key: number, change: Partial<ChosenService>) =>
    setDone((all) => all.map((item) => (item.key === key ? { ...item, ...change } : item)));
  function addService(key: string) {
    const sold = menu.find((other) => other.key === key);
    if (!sold) return;
    const able = whoDoes(sold.service);
    setDone((all) => [...all, { key: Math.max(0, ...all.map((item) => item.key)) + 1, sold, staffId: able.length === 1 ? able[0].id : "", extras: [] }]);
  }
  const methodOptions = METHODS.map((m) => <option key={m.value} value={m.value}>{m.label}</option>);

  return (
    <Modal
      open
      onClose={onClose}
      title={booking ? "Take payment" : "New sale"}
      description={booking && `${booking.customer_name}, ${booking.service_name}`}
      footer={
        <>
          <Button variant="ghost" onClick={onClose} disabled={busy}>Back</Button>
          <Button type="submit" form="payment-form" loading={busy}>Record {formatMoney((now !== null ? nowCents ?? 0 : Math.max(0, total)) / 100)}</Button>
        </>
      }
    >
      <form id="payment-form" className="space-y-5" onSubmit={submit}>
        {error && <p className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{error}</p>}
        <div className="space-y-2 text-sm">
          {booking?.services.map((part) => (
            <p key={part.id} className="flex justify-between gap-4 font-medium text-ink">
              <span>{part.service_name}{booking.services.length > 1 && part.staff_name && <span className="font-normal text-taupe"> {part.staff_name}</span>}</span>
              <span className="tabular">{formatMoney(part.price)}</span>
            </p>
          ))}
          {done.map((item, n) => {
            const label = `${item.sold.name}${done.filter((other) => other.sold.key === item.sold.key).length > 1 ? ` (${n + 1})` : ""}`;
            return (
              <div key={item.key} role="group" aria-label={label} className="space-y-2 rounded-sm border border-line/80 p-3">
                <div className="grid grid-cols-[1fr_auto_auto] items-center gap-2">
                  <span className="min-w-0 break-words font-medium text-ink">{item.sold.name}</span>
                  <span className="tabular">{formatMoney(item.sold.price)}</span>
                  <Button type="button" variant="ghost" size="icon" aria-label={`Remove ${label}`} onClick={() => setDone((all) => all.filter((other) => other.key !== item.key))}>
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </div>
                {whoDoes(item.sold.service).length > 0 && (
                  <Dropdown aria-label={`Who did ${label}`} value={item.staffId} onChange={(e) => setService(item.key, { staffId: e.target.value })}>
                    <option value="">Who did it?</option>
                    {whoDoes(item.sold.service).map((member) => <option key={member.id} value={member.id}>{member.name}</option>)}
                  </Dropdown>
                )}
                {item.extras.map((extra, i) => {
                  const change = (part: Partial<typeof extra>) => setService(item.key, { extras: item.extras.map((other, j) => (j === i ? { ...other, ...part } : other)) });
                  return (
                    <div key={i} className="grid grid-cols-[1fr_7rem_auto] gap-2">
                      <Input aria-label={`Extra ${i + 1} for ${label}`} placeholder="Such as long hair" required maxLength={150} value={extra.name} onChange={(e) => change({ name: e.target.value })} />
                      <Input aria-label={`Price of extra ${i + 1} for ${label}`} placeholder="Rs." inputMode="decimal" required value={extra.price} onChange={(e) => change({ price: e.target.value })} />
                      <Button type="button" variant="ghost" size="icon" aria-label={`Remove extra ${i + 1} for ${label}`} onClick={() => setService(item.key, { extras: item.extras.filter((_, j) => j !== i) })}>
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  );
                })}
                {item.extras.length < 10 && (
                  <Button type="button" variant="ghost" size="sm" onClick={() => setService(item.key, { extras: [...item.extras, { name: "", price: "" }] })}>
                    <Plus className="h-3.5 w-3.5" aria-hidden /> Add an extra
                  </Button>
                )}
              </div>
            );
          })}
          {!booking && menu.length > 0 && done.length < 20 && (
            <Dropdown aria-label="Add a service" value="" onChange={(e) => addService(e.target.value)}>
              <option value="">Add a service</option>
              {menu.map((item) => <option key={item.key} value={item.key}>{item.name}, {formatMoney(item.price)}</option>)}
            </Dropdown>
          )}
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
              {booking && booking.services.length > 1 && (
                <Dropdown aria-label={`Extra ${i + 1} goes with`} value={extra.booked_service_id ?? booking.services[0].id} onChange={(e) => setExtra(i, { booked_service_id: e.target.value })}>
                  {booking.services.map((part) => <option key={part.id} value={part.id}>With {part.service_name}{part.staff_name && `, ${part.staff_name}`}</option>)}
                </Dropdown>
              )}
            </div>
          ))}
          {booking && extras.length < 20 && (
            <Button type="button" variant="ghost" size="sm" onClick={() => setExtras((all) => [...all, { name: "", price: "" }])}>
              <Plus className="h-3.5 w-3.5" aria-hidden /> Add an extra
            </Button>
          )}
        </div>
        {!booking && now === null && (
          <Field label="Client" htmlFor="sale-client" optional>
            <Input id="sale-client" maxLength={150} value={customer} onChange={(e) => setCustomer(e.target.value)} />
          </Field>
        )}
        {offers && offers.promotions.length + offers.packages.length > 0 && (
          <Field label="Promotion or package" htmlFor="offer" optional hint={usedPackage && "It pays for one service. The stylist earns no commission on it."}>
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
        {now === null && <Button type="button" variant="ghost" size="sm" onClick={() => setSplit(split ? null : { method: method === "cash" ? "card" : "cash", amount: "" })}>
          {split ? "Paid in one way" : "Paid in two ways"}
        </Button>}
        {total > 0 && (
          <label className="flex items-center gap-2.5 text-sm text-ink">
            <input type="checkbox" className="h-4 w-4 accent-accent" checked={now !== null} onChange={(e) => { setNow(e.target.checked ? "" : null); setSplit(null); }} />
            The client pays the rest later
          </label>
        )}
        {now !== null && (
          <div className="space-y-4 rounded-sm border border-line/80 p-3">
            {!booking && <ClientPicker value={client} onChange={setClient} />}
            <Field label="Paid now (Rs.)" htmlFor="paid-now" hint={nowCents !== null && nowCents < total ? `${formatMoney((total - nowCents) / 100)} will be owed` : "0 if nothing is paid today"}>
              <Input id="paid-now" inputMode="decimal" required value={now} onChange={(e) => setNow(e.target.value)} />
            </Field>
          </div>
        )}
        <p className="flex justify-between border-t border-line pt-4 font-serif text-2xl font-semibold text-ink" aria-live="polite">
          <span>Total</span><span className="tabular">{formatMoney(Math.max(0, total) / 100)}</span>
        </p>
      </form>
    </Modal>
  );
}
