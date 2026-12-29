"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { formatMoney } from "@/lib/format";
import { ClientPackage, fetchClientPackages, fetchPackages, longDay, Package, sellPackage } from "@/lib/offers";
import { METHODS, PaymentMethod, Sale } from "@/lib/sales";
import ReceiptModal from "@/components/admin/ReceiptModal";
import Button from "@/components/ui/Button";
import Dropdown from "@/components/ui/Dropdown";
import Field from "@/components/ui/Field";
import Modal from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";

const STATE = { active: "", over: "too late to use", used_up: "all used", refunded: "refunded" };

/** Nothing is shown to a salon that has no packages. */
export default function ClientPackages({ clientId, clientName }: { clientId: string; clientName: string }) {
  const { showToast } = useToast();
  const [bought, setBought] = useState<ClientPackage[]>([]);
  const [offered, setOffered] = useState<Package[]>([]);
  const [failed, setFailed] = useState(false);
  // One for each sale, so pressing twice sells once.
  const [selling, setSelling] = useState<string | null>(null);
  const [chosen, setChosen] = useState("");
  const [method, setMethod] = useState<PaymentMethod>("cash");
  const [busy, setBusy] = useState(false);
  const [receipt, setReceipt] = useState<Sale | null>(null);

  const load = useCallback(async () => {
    try {
      const [theirs, all] = await Promise.all([fetchClientPackages(clientId), fetchPackages()]);
      setBought(theirs);
      setOffered(all.filter((p) => !p.archived));
      setFailed(false);
    } catch {
      setFailed(true);
    }
  }, [clientId]);

  useEffect(() => {
    load();
  }, [load]);

  async function sell(event: FormEvent) {
    event.preventDefault();
    if (!selling) return;
    setBusy(true);
    try {
      const sale = await sellPackage(clientId, { request_id: selling, package_id: chosen, method });
      setSelling(null);
      setReceipt(sale);
      showToast("Package sold", "success");
      await load();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "That didn't work. Try again.", "error");
    } finally {
      setBusy(false);
    }
  }

  if (failed) return <p className="border-t border-hairline p-5 text-sm text-taupe">Packages couldn&rsquo;t be loaded. <button type="button" className="text-accent underline underline-offset-4" onClick={load}>Try again</button></p>;
  if (bought.length + offered.length === 0) return null;
  const price = offered.find((p) => p.id === chosen)?.price;

  return (
    <div className="border-t border-hairline p-5">
      <div className="flex items-center justify-between gap-3">
        <h3 className="text-[15px] font-semibold text-ink">Packages</h3>
        {offered.length > 0 && (
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              setChosen(offered[0].id);
              setSelling(crypto.randomUUID());
            }}
          >
            Sell a package
          </Button>
        )}
      </div>
      {bought.length === 0 && <p className="mt-2 text-sm text-taupe">None bought yet.</p>}
      <ul className="mt-2 space-y-2 text-sm">
        {bought.map((p) => (
          <li key={p.id} className="text-ink">
            {p.name} <span className="text-taupe">{p.service_name}, {p.left} of {p.visits} visits left, until {longDay(p.last_day)}{STATE[p.state] && `, ${STATE[p.state]}`}</span>
          </li>
        ))}
      </ul>
      {selling && (
        <Modal
          open
          size="sm"
          onClose={() => setSelling(null)}
          title="Sell a package"
          description={clientName}
          footer={
            <>
              <Button variant="ghost" onClick={() => setSelling(null)} disabled={busy}>Back</Button>
              <Button type="submit" form="sell-package" loading={busy}>Record {formatMoney(price ?? 0)}</Button>
            </>
          }
        >
          <form id="sell-package" className="space-y-4" onSubmit={sell}>
            <Field label="Package" htmlFor="package">
              <Dropdown id="package" value={chosen} onChange={(e) => setChosen(e.target.value)}>
                {offered.map((p) => <option key={p.id} value={p.id}>{p.name}, {formatMoney(p.price)}</option>)}
              </Dropdown>
            </Field>
            <Field label="Paid by" htmlFor="package-method">
              <Dropdown id="package-method" value={method} onChange={(e) => setMethod(e.target.value as PaymentMethod)}>
                {METHODS.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
              </Dropdown>
            </Field>
          </form>
        </Modal>
      )}
      {receipt && (
        <ReceiptModal
          sale={receipt}
          onClose={() => setReceipt(null)}
          onChanged={(changed) => {
            setReceipt(changed);
            load();
          }}
        />
      )}
    </div>
  );
}
