"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Plus, Wallet } from "lucide-react";
import { adminFetch } from "@/lib/adminApi";
import { formatMoney } from "@/lib/format";
import { formatDate, fromIsoDate, startOfDay, toIsoDate } from "@/lib/salonTime";
import { fromCents, toCents } from "@/lib/sales";
import PeriodPicker, { periodQuery, thisMonth } from "@/components/admin/PeriodPicker";
import Button from "@/components/ui/Button";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import Dropdown from "@/components/ui/Dropdown";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import StatCard from "@/components/ui/StatCard";
import { useToast } from "@/components/ui/Toast";

const CATEGORY: Record<string, string> = {
  rent: "Rent", wages: "Wages and commission", supplies: "Supplies", utilities: "Electricity, water, phone", marketing: "Marketing", other: "Other",
};

interface Expense {
  id: string;
  day: string;
  category: string;
  description: string;
  amount: number;
}

interface CashFlow {
  income: number;
  spent: number;
  left: number;
  categories: { category: string; amount: number }[];
  expenses: Expense[];
}

export default function ExpensesPage() {
  const [days, setDays] = useState(thisMonth);
  const [flow, setFlow] = useState<CashFlow | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<{ id: string | null; day: string; category: string; description: string; amount: string } | null>(null);
  const [deleting, setDeleting] = useState<Expense | null>(null);
  const [saving, setSaving] = useState(false);
  const { showToast } = useToast();

  const load = useCallback(async () => {
    setError(null);
    try {
      setFlow(await adminFetch<CashFlow>(`/dashboard/expenses?${periodQuery(days)}`));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't load expenses. Check your connection and try again.");
    }
  }, [days]);

  useEffect(() => {
    load();
  }, [load]);

  async function send(path: string, method: string, body: object | null, done: string) {
    setSaving(true);
    try {
      await adminFetch(`/dashboard/expenses${path}`, { method, ...(body && { body: JSON.stringify(body) }) });
      setEditing(null);
      showToast(done, "success");
      await load();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Couldn't save. Try again.", "error");
    } finally {
      setSaving(false);
      setDeleting(null);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!editing) return;
    const cents = toCents(editing.amount);
    if (!cents) return showToast("Enter an amount, such as 1250 or 1250.50.", "error");
    const { id, ...rest } = editing;
    send(id ? `/${id}` : "", id ? "PUT" : "POST", { ...rest, amount: fromCents(cents) }, "Expense saved");
  }

  const add = () => setEditing({ id: null, day: toIsoDate(startOfDay(new Date())), category: "supplies", description: "", amount: "" });
  const set = (key: "day" | "category" | "description" | "amount") => (event: { target: { value: string } }) =>
    setEditing((form) => form && { ...form, [key]: event.target.value });

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Money" title="Expenses" description="What you spend, set against the payments you recorded." actions={<Button onClick={add}><Plus className="h-4 w-4" aria-hidden /> Add expense</Button>} />
      <PeriodPicker value={days} onChange={setDays} />
      {error && <ErrorState message={error} onRetry={load} />}
      {!flow && !error && <Skeleton className="h-72 rounded-lg" />}
      {flow && !error && (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <StatCard label="Left" value={formatMoney(flow.left)} tone="forest" detail="Income less expenses" />
            <StatCard label="Income" value={formatMoney(flow.income)} detail="Payments less refunds" />
            <StatCard label="Spent" value={formatMoney(flow.spent)} />
          </div>
          {flow.categories.length > 1 && (
            <ul className="flex flex-wrap gap-x-8 gap-y-2 rounded-lg border border-line/80 bg-card px-5 py-4 text-sm shadow-xs" aria-label="By category">
              {flow.categories.map((c) => (
                <li key={c.category}><span className="text-taupe">{CATEGORY[c.category]}</span> <span className="font-semibold tabular text-ink">{formatMoney(c.amount)}</span></li>
              ))}
            </ul>
          )}
          {flow.expenses.length === 0 ? (
            <EmptyState icon={Wallet} title="No expenses in these days" description="Add rent, supplies, wages and anything else you pay for." />
          ) : (
            <ul className="divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs">
              {flow.expenses.map((expense) => {
                const name = expense.description || CATEGORY[expense.category];
                return (
                  <li key={expense.id} className="flex flex-wrap items-center gap-x-6 gap-y-1 px-5 py-3.5 text-sm">
                    <div className="min-w-0 flex-1 basis-48">
                      <p className="break-words font-medium text-ink">{name}</p>
                      <p className="text-taupe">{formatDate(fromIsoDate(expense.day), { day: "numeric", month: "short", year: "numeric" })}{expense.description && `, ${CATEGORY[expense.category].toLowerCase()}`}</p>
                    </div>
                    <span className="font-semibold tabular text-ink">{formatMoney(expense.amount)}</span>
                    <div className="flex gap-1">
                      <Button variant="ghost" size="sm" aria-label={`Edit ${name}`} onClick={() => setEditing({ ...expense, amount: fromCents(Math.round(expense.amount * 100)) })}>Edit</Button>
                      <Button variant="danger-ghost" size="sm" aria-label={`Delete ${name}`} onClick={() => setDeleting(expense)}>Delete</Button>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </>
      )}
      {editing && (
        <Modal
          open
          size="sm"
          onClose={() => setEditing(null)}
          title={editing.id ? "Edit expense" : "Add expense"}
          footer={
            <>
              <Button variant="ghost" onClick={() => setEditing(null)} disabled={saving}>Back</Button>
              <Button type="submit" form="expense-form" loading={saving}>Save</Button>
            </>
          }
        >
          <form id="expense-form" className="space-y-4" onSubmit={submit}>
            <Field label="Amount (Rs.)" htmlFor="expense-amount"><Input id="expense-amount" inputMode="decimal" required value={editing.amount} onChange={set("amount")} /></Field>
            <Field label="Category" htmlFor="expense-category">
              <Dropdown id="expense-category" value={editing.category} onChange={set("category")}>
                {Object.entries(CATEGORY).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </Dropdown>
            </Field>
            <Field label="Day" htmlFor="expense-day"><Input id="expense-day" type="date" required value={editing.day} onChange={set("day")} /></Field>
            <Field label="What for" htmlFor="expense-description" optional><Input id="expense-description" maxLength={200} value={editing.description} onChange={set("description")} /></Field>
          </form>
        </Modal>
      )}
      <ConfirmDialog
        open={deleting !== null}
        title="Delete this expense?"
        description={deleting && `${formatMoney(deleting.amount)} on ${formatDate(fromIsoDate(deleting.day), { day: "numeric", month: "long" })} will no longer count.`}
        confirmLabel="Delete expense"
        loading={saving}
        onConfirm={() => deleting && send(`/${deleting.id}`, "DELETE", null, "Expense deleted")}
        onCancel={() => setDeleting(null)}
      />
    </div>
  );
}
