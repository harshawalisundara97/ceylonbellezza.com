"use client";

import { FormEvent, useState } from "react";
import { createPortal } from "react-dom";
import { Banknote, Mail, Printer, Undo2 } from "lucide-react";
import { addPayment, cancelSale, emailReceipt, fromCents, METHODS, PaymentMethod, refundSale, Sale, toCents, writeOff } from "@/lib/sales";
import { formatMoney } from "@/lib/format";
import Button from "@/components/ui/Button";
import Dropdown from "@/components/ui/Dropdown";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";
import { useAdminSalon } from "./AdminSalonContext";
import Receipt from "./Receipt";

export default function ReceiptModal({ sale, onClose, onChanged }: { sale: Sale; onClose: () => void; onChanged: (sale: Sale) => void }) {
  const { salon } = useAdminSalon();
  const { showToast } = useToast();
  const left = sale.paid - sale.refunded;
  const free = sale.paid === 0; // nothing to refund, only to undo
  const [refunding, setRefunding] = useState(false);
  // Paying what is owed, or giving up on it. One id for each payment, so pressing twice counts once.
  const [settling, setSettling] = useState<{ kind: "pay"; requestId: string } | { kind: "write-off" } | null>(null);
  const [amount, setAmount] = useState("");
  const [method, setMethod] = useState<PaymentMethod>("cash");
  const [reason, setReason] = useState("");
  const [restock, setRestock] = useState(false);
  const hasProducts = sale.lines.some((item) => item.kind === "product");
  const isFullRefund = free || toCents(amount) === Math.round(left * 100);
  const [busy, setBusy] = useState(false);

  async function run(action: () => Promise<void>) {
    setBusy(true);
    try {
      await action();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "That didn't work. Try again.", "error");
    } finally {
      setBusy(false);
    }
  }

  function refund(event: FormEvent) {
    event.preventDefault();
    if (free) {
      return run(async () => {
        onChanged(await cancelSale(sale.id, { reason, restock }));
        setRefunding(false);
        showToast(sale.booking_id ? "Undone. The booking can be paid again." : "Undone", "success");
      });
    }
    const cents = toCents(amount);
    if (!cents) return showToast("Enter the amount to refund.", "error");
    run(async () => {
      onChanged(await refundSale(sale.id, { method, amount: fromCents(cents), reason, restock: restock && isFullRefund }));
      setRefunding(false);
      showToast("Refund recorded", "success");
    });
  }

  function settle(event: FormEvent) {
    event.preventDefault();
    if (!settling) return;
    const cents = toCents(amount);
    if (settling.kind === "pay" && !cents) return showToast("Enter the amount paid.", "error");
    run(async () => {
      onChanged(settling.kind === "pay" ? await addPayment(sale.id, { method, amount: fromCents(cents ?? 0), request_id: settling.requestId }) : await writeOff(sale.id, reason));
      showToast(settling.kind === "pay" ? "Payment recorded" : "Written off", "success");
      setSettling(null);
    });
  }

  const sendEmail = () =>
    run(async () => {
      const { email_sent } = await emailReceipt(sale.id);
      showToast(email_sent ? "The receipt is on its way" : "Email isn't set up. You can print the receipt instead.", email_sent ? "success" : "error");
    });

  const footer = settling ? (
    <>
      <Button variant="ghost" onClick={() => setSettling(null)} disabled={busy}>Back</Button>
      <Button type="submit" form="settle-form" loading={busy}>{settling.kind === "pay" ? "Record payment" : "Write off"}</Button>
    </>
  ) : refunding ? (
    <>
      <Button variant="ghost" onClick={() => setRefunding(false)} disabled={busy}>Back</Button>
      <Button type="submit" form="refund-form" loading={busy}>{free ? "Undo" : "Record refund"}</Button>
    </>
  ) : (
    <>
      {!sale.cancelled && (
        <Button
          variant="danger-ghost"
          className="sm:mr-auto"
          onClick={() => {
            setAmount(fromCents(Math.round(left * 100)));
            setRefunding(true);
          }}
        >
          <Undo2 className="h-4 w-4" aria-hidden /> {free ? "Undo" : "Refund"}
        </Button>
      )}
      {sale.booking_id && <Button variant="secondary" onClick={sendEmail} loading={busy}><Mail className="h-4 w-4" aria-hidden /> Email</Button>}
      <Button variant="secondary" onClick={() => window.print()}><Printer className="h-4 w-4" aria-hidden /> Print</Button>
    </>
  );

  return (
    <>
      <Modal open onClose={onClose} title={settling ? (settling.kind === "pay" ? `Payment for receipt ${sale.number}` : `Write off receipt ${sale.number}`) : refunding ? `${free ? "Undo" : "Refund"} receipt ${sale.number}` : `Receipt ${sale.number}`} footer={footer} size="sm">
        {settling ? (
          <form id="settle-form" className="space-y-4" onSubmit={settle}>
            {settling.kind === "pay" ? (
              <>
                <Field label="Amount" htmlFor="settle-amount" hint={`${formatMoney(sale.owed)} is owed`}>
                  <Input id="settle-amount" inputMode="decimal" required value={amount} onChange={(e) => setAmount(e.target.value)} />
                </Field>
                <Field label="Paid by" htmlFor="settle-method">
                  <Dropdown id="settle-method" value={method} onChange={(e) => setMethod(e.target.value as PaymentMethod)}>
                    {METHODS.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
                  </Dropdown>
                </Field>
              </>
            ) : (
              <>
                <p className="text-sm text-taupe">{formatMoney(sale.owed)} will no longer be owed. This can&rsquo;t be undone. What was paid and the stylist&rsquo;s commission stay.</p>
                <Field label="Reason" htmlFor="settle-reason"><Input id="settle-reason" required maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
              </>
            )}
          </form>
        ) : refunding ? (
          <form id="refund-form" className="space-y-4" onSubmit={refund}>
            <p className="text-sm text-taupe">
              {free ? "Nothing was paid, so there is nothing to give back. A package gets its visit back." : "This records money you give back yourself. Nothing is sent to a card or bank from here."}
              {sale.lines.some((item) => item.kind === "package") && " With a full refund, the package can't be used any more."}
              {sale.owed > 0 && (free ? " Nothing will be owed." : " What is still owed stays owed, unless you give back everything that was paid.")}
            </p>
            {!free && <>
            <Field label="Amount" htmlFor="refund-amount" hint={`Up to ${formatMoney(left)}`}>
              <Input id="refund-amount" inputMode="decimal" required value={amount} onChange={(e) => setAmount(e.target.value)} />
            </Field>
            <Field label="Given back by" htmlFor="refund-method">
              <Dropdown id="refund-method" value={method} onChange={(e) => setMethod(e.target.value as PaymentMethod)}>
                {METHODS.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
              </Dropdown>
            </Field>
            </>}
            <Field label="Reason" htmlFor="refund-reason">
              <Input id="refund-reason" required maxLength={200} value={reason} onChange={(e) => setReason(e.target.value)} />
            </Field>
            {hasProducts && (
              <label className="flex items-start gap-2.5 text-sm text-ink">
                <input type="checkbox" className="mt-0.5 h-4 w-4 accent-accent" checked={restock && isFullRefund} disabled={!isFullRefund} onChange={(e) => setRestock(e.target.checked)} />
                <span>Put the products back in stock{!isFullRefund && <span className="block text-xs text-taupe">Only with a full refund. Otherwise change the stock on the Products page.</span>}</span>
              </label>
            )}
          </form>
        ) : (
          <>
            <Receipt sale={sale} salon={salon} />
            {sale.owed > 0 && (
              <div className="mt-5 flex flex-wrap gap-2">
                <Button size="sm" onClick={() => { setAmount(fromCents(Math.round(sale.owed * 100))); setSettling({ kind: "pay", requestId: crypto.randomUUID() }); }}><Banknote className="h-4 w-4" aria-hidden /> Take a payment</Button>
                <Button size="sm" variant="ghost" onClick={() => { setReason(""); setSettling({ kind: "write-off" }); }}>It won&rsquo;t be paid</Button>
              </div>
            )}
          </>
        )}
      </Modal>
      {createPortal(<div className="print-only"><Receipt sale={sale} salon={salon} /></div>, document.body)}
    </>
  );
}
