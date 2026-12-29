"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Package, Plus } from "lucide-react";
import { adminFetch } from "@/lib/adminApi";
import { formatMoney } from "@/lib/format";
import { fetchProducts, fromCents, Product, toCents } from "@/lib/sales";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";

const EMPTY = { name: "", price: "", stock: "0", low_stock_at: "0", change: "", reason: "" };
type Editing = { kind: "new" } | { kind: "edit" | "stock"; product: Product };

export default function ProductsPage() {
  const [products, setProducts] = useState<Product[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [onlyLow, setOnlyLow] = useState(false);
  const [editing, setEditing] = useState<Editing | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [saving, setSaving] = useState(false);
  const { showToast } = useToast();

  const load = useCallback(async () => {
    setError(null);
    try {
      setProducts(await fetchProducts());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load products. Check your connection and try again.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  function open(next: Editing) {
    setForm(next.kind === "new" ? EMPTY : { ...EMPTY, name: next.product.name, price: fromCents(Math.round(next.product.price * 100)), low_stock_at: String(next.product.low_stock_at) });
    setEditing(next);
  }

  async function send(path: string, method: string, body: object, done: string) {
    setSaving(true);
    try {
      await adminFetch(`/dashboard/products${path}`, { method, body: JSON.stringify(body) });
      setEditing(null);
      showToast(done, "success");
      await load();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Couldn't save. Try again.", "error");
    } finally {
      setSaving(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!editing) return;
    if (editing.kind === "stock") return send(`/${editing.product.id}/stock`, "POST", { change: Number(form.change), reason: form.reason }, "Stock changed");
    const cents = toCents(form.price);
    if (cents === null) return showToast("Enter a price, such as 1250 or 1250.50.", "error");
    const body = { name: form.name, price: fromCents(cents), low_stock_at: Number(form.low_stock_at) };
    if (editing.kind === "new") send("", "POST", { ...body, stock: Number(form.stock) }, `${form.name} added`);
    else send(`/${editing.product.id}`, "PATCH", body, `${form.name} updated`);
  }

  const set = (key: keyof typeof EMPTY) => (event: { target: { value: string } }) => setForm({ ...form, [key]: event.target.value });
  const low = products?.filter((product) => product.low).length ?? 0;
  const shown = products?.filter((product) => !onlyLow || product.low) ?? [];
  const add = <Button onClick={() => open({ kind: "new" })}><Plus className="h-4 w-4" aria-hidden /> Add product</Button>;

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Money" title="Products" description="What you sell over the counter. Each sale lowers the stock." actions={add} />
      {error && <ErrorState message={error} onRetry={load} />}
      {!products && !error && <Skeleton className="h-72 rounded-lg" />}
      {products?.length === 0 && <EmptyState icon={Package} title="No products yet" description="Add shampoo, colour or anything else clients take home." />}
      {products && products.length > 0 && (
        <>
          <Button variant={onlyLow ? "primary" : "secondary"} size="sm" aria-pressed={onlyLow} onClick={() => setOnlyLow(!onlyLow)}>Running low ({low})</Button>
          {shown.length === 0 ? (
            <EmptyState icon={Package} title="Nothing is running low" compact />
          ) : (
            <ul className="divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs">
              {shown.map((product) => (
                <li key={product.id} className="flex flex-wrap items-center gap-x-6 gap-y-2 px-5 py-4">
                  <div className="min-w-0 flex-1 basis-48">
                    <p className="break-words font-medium text-ink">{product.name} {product.archived && <Badge variant="neutral">Archived</Badge>}</p>
                    <p className="text-[13px] text-taupe">{formatMoney(product.price)}</p>
                  </div>
                  <p className={product.low ? "text-sm font-semibold text-danger" : "text-sm text-ink"}>{product.stock} in stock{product.low && ", running low"}</p>
                  <div className="flex gap-1">
                    <Button variant="ghost" size="sm" onClick={() => open({ kind: "stock", product })} aria-label={`Change the stock of ${product.name}`}>Stock</Button>
                    <Button variant="ghost" size="sm" onClick={() => open({ kind: "edit", product })} aria-label={`Edit ${product.name}`}>Edit</Button>
                    <Button
                      variant="ghost"
                      size="sm"
                      disabled={saving}
                      aria-label={`${product.archived ? "Restore" : "Archive"} ${product.name}`}
                      onClick={() => send(`/${product.id}/archived`, "PUT", { archived: !product.archived }, product.archived ? `${product.name} is back` : `${product.name} archived`)}
                    >
                      {product.archived ? "Restore" : "Archive"}
                    </Button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
      {editing && (
        <Modal
          open
          size="sm"
          onClose={() => setEditing(null)}
          title={editing.kind === "new" ? "Add product" : editing.kind === "edit" ? "Edit product" : "Change stock"}
          description={editing.kind === "stock" ? `${editing.product.name}, ${editing.product.stock} in stock` : undefined}
          footer={
            <>
              <Button variant="ghost" onClick={() => setEditing(null)} disabled={saving}>Back</Button>
              <Button type="submit" form="product-form" loading={saving}>Save</Button>
            </>
          }
        >
          <form id="product-form" className="space-y-4" onSubmit={submit}>
            {editing.kind === "stock" ? (
              <>
                <Field label="Change" htmlFor="product-change" hint="12 for a delivery of twelve, -1 for one that broke.">
                  <Input id="product-change" type="number" step={1} required value={form.change} onChange={set("change")} />
                </Field>
                <Field label="Reason" htmlFor="product-reason">
                  <Input id="product-reason" required maxLength={100} value={form.reason} onChange={set("reason")} />
                </Field>
              </>
            ) : (
              <>
                <Field label="Name" htmlFor="product-name"><Input id="product-name" required maxLength={150} value={form.name} onChange={set("name")} /></Field>
                <Field label="Price (Rs.)" htmlFor="product-price"><Input id="product-price" inputMode="decimal" required value={form.price} onChange={set("price")} /></Field>
                {editing.kind === "new" && (
                  <Field label="In stock now" htmlFor="product-stock"><Input id="product-stock" type="number" min={0} step={1} required value={form.stock} onChange={set("stock")} /></Field>
                )}
                <Field label="Running low at" htmlFor="product-low" hint="It joins the running low list at this many or fewer.">
                  <Input id="product-low" type="number" min={0} step={1} required value={form.low_stock_at} onChange={set("low_stock_at")} />
                </Field>
              </>
            )}
          </form>
        </Modal>
      )}
    </div>
  );
}
