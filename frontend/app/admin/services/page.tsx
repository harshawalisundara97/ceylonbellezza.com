"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Archive, ArchiveRestore, Clock3, Pencil, FileUp, Plus, Scissors, Trash2 } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { AdminService } from "@/lib/adminData";
import { fetchServiceCounts } from "@/lib/reports";
import { formatCurrency } from "@/lib/format";
import { PageHeader } from "@/components/ui/PageHeading";
import Badge from "@/components/ui/Badge";
import OptionsEditor, { OptionDraft, optionsProblem } from "@/components/admin/OptionsEditor";
import ImportModal from "@/components/admin/ImportModal";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Textarea from "@/components/ui/Textarea";
import Field from "@/components/ui/Field";
import Modal from "@/components/ui/Modal";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import SearchInput from "@/components/ui/SearchInput";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";

const EMPTY_FORM = { name: "", description: "", category: "", price: "", duration_minutes: "", options: [] as OptionDraft[] };
const DURATION_PRESETS = [15, 30, 45, 60, 90, 120];

function titleCase(s: string) {
  return s.replace(/\b\w/g, (c) => c.toUpperCase());
}

export default function ServicesPage() {
  const [services, setServices] = useState<AdminService[]>([]);
  const [bookingCount, setBookingCount] = useState<Map<string, number>>(new Map());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formErrors, setFormErrors] = useState<Record<string, string>>({});
  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState<AdminService | null>(null);
  const [archiving, setArchiving] = useState<string | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<string>("all");
  const { showToast } = useToast();

  const [importing, setImporting] = useState(false);

  const loadServices = useCallback(async () => {
    setServices(await adminFetch<AdminService[]>("/dashboard/services"));
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      await Promise.all([loadServices(), fetchServiceCounts().then(setBookingCount).catch(() => setBookingCount(new Map()))]);
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Couldn't load services. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
  }, [loadServices]);

  useEffect(() => {
    load();
  }, [load]);

  const categories = useMemo(() => Array.from(new Set(services.map((s) => s.category.trim().toLowerCase()))).sort(), [services]);

  const grouped = useMemo(() => {
    const q = query.trim().toLowerCase();
    const filtered = services.filter(
      (s) =>
        (category === "all" || s.category.trim().toLowerCase() === category) &&
        (!q || `${s.name} ${s.description} ${s.category}`.toLowerCase().includes(q))
    );
    const groups = new Map<string, AdminService[]>();
    for (const s of filtered) {
      const key = s.category.trim().toLowerCase();
      groups.set(key, [...(groups.get(key) ?? []), s]);
    }
    return Array.from(groups.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([key, list]) => [key, list.sort((a, b) => a.price - b.price)] as const);
  }, [services, query, category]);

  function openCreate() {
    setEditingId(null);
    setForm({ ...EMPTY_FORM, category: category !== "all" ? category : "" });
    setFormErrors({});
    setFormOpen(true);
  }

  function openEdit(service: AdminService) {
    setEditingId(service.id);
    setForm({
      name: service.name,
      description: service.description,
      category: service.category,
      price: String(service.price),
      duration_minutes: String(service.duration_minutes),
      options: service.options.map((option, key) => ({
        key, id: option.id, name: option.name, price: String(option.price), duration_minutes: String(option.duration_minutes),
      })),
    });
    setFormErrors({});
    setFormOpen(true);
  }

  /** The price and length that are there become the first option. */
  const addOptions = () =>
    setForm((f) => ({
      ...f,
      options: [
        { key: 0, name: "", price: f.price, duration_minutes: f.duration_minutes },
        { key: 1, name: "", price: "", duration_minutes: "" },
      ],
    }));

  /** One way to have a service is no choice, so its price and length are then the service's own. */
  const changeOptions = (options: OptionDraft[]) =>
    setForm((f) => (options.length > 1 ? { ...f, options } : { ...f, options: [], price: options[0].price, duration_minutes: options[0].duration_minutes }));

  function validate() {
    const errors: Record<string, string> = {};
    if (!form.name.trim()) errors.name = "Give the service a name.";
    if (!form.category.trim()) errors.category = "Choose or type a category.";
    if (form.options.length > 0) {
      const problem = optionsProblem(form.options);
      if (problem) errors.options = problem;
    } else {
      const price = Number(form.price);
      if (form.price === "" || Number.isNaN(price) || price < 0) errors.price = "Enter a price of 0 or more.";
      const dur = Number(form.duration_minutes);
      if (form.duration_minutes === "" || !Number.isInteger(dur) || dur <= 0) errors.duration_minutes = "Enter the length in whole minutes.";
    }
    setFormErrors(errors);
    return Object.keys(errors).length === 0;
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!validate()) return;
    setSaving(true);
    const options = form.options.map(({ id, name, price, duration_minutes }) => ({
      id, name: name.trim(), price: Number(price), duration_minutes: Number(duration_minutes),
    }));
    const payload = {
      name: form.name.trim(),
      description: form.description.trim(),
      category: form.category.trim().toLowerCase(),
      // With options, the API takes these from them.
      price: options[0]?.price ?? Number(form.price),
      duration_minutes: options[0]?.duration_minutes ?? Number(form.duration_minutes),
      options,
    };
    try {
      if (editingId) {
        await adminFetch(`/dashboard/services/${editingId}`, { method: "PATCH", body: JSON.stringify(payload) });
      } else {
        await adminFetch("/dashboard/services", { method: "POST", body: JSON.stringify(payload) });
      }
      setFormOpen(false);
      await loadServices();
      showToast(editingId ? `${payload.name} updated` : `${payload.name} added to your menu`, "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't save the service. Try again.", "error");
    } finally {
      setSaving(false);
    }
  }

  async function setArchived(item: AdminService, archived: boolean) {
    setArchiving(item.id);
    try {
      await adminFetch(`/dashboard/services/${item.id}/archived`, { method: "PUT", body: JSON.stringify({ archived }) });
      await loadServices();
      showToast(archived ? `${item.name} archived. Clients no longer see it.` : `${item.name} is back`, "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't save. Try again.", "error");
    } finally {
      setArchiving(null);
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    setDeleteBusy(true);
    try {
      await adminFetch<void>(`/dashboard/services/${deleting.id}`, { method: "DELETE" });
      showToast(`${deleting.name} removed from your menu`, "success");
      setDeleting(null);
      await loadServices();
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't delete the service. Try again.", "error");
      setDeleting(null);
    } finally {
      setDeleteBusy(false);
    }
  }

  const priceRange = services.length
    ? `${formatCurrency(Math.min(...services.map((s) => s.price)))} – ${formatCurrency(Math.max(...services.flatMap((s) => [s, ...s.options].map((way) => way.price))))}`
    : null;

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Your salon"
        title="Services"
        description={
          services.length
            ? `${services.length} services in ${categories.length} ${categories.length === 1 ? "category" : "categories"} · ${priceRange}`
            : "Your service menu, as clients see it when booking."
        }
        actions={
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => setImporting(true)}><FileUp className="h-4 w-4" aria-hidden /> Import</Button>
            <Button onClick={openCreate}><Plus className="h-4 w-4" aria-hidden /> Add service</Button>
          </div>
        }
      />
      {importing && <ImportModal kind="services" onClose={() => setImporting(false)} onSaved={() => { setImporting(false); load(); }} />}

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : loading ? (
        <div className="space-y-3">
          <Skeleton className="h-12 rounded-lg" />
          <Skeleton className="h-72 rounded-lg" />
        </div>
      ) : services.length === 0 ? (
        <EmptyState
          icon={Scissors}
          title="Build your service menu"
          description="Add each treatment with its price and length. The length sets how much time it takes up in the booking calendar."
          action={<Button onClick={openCreate}><Plus className="h-4 w-4" aria-hidden /> Add your first service</Button>}
        />
      ) : (
        <>
          <div className="flex flex-col gap-3 md:flex-row md:items-center">
            <div className="flex flex-wrap gap-2" role="group" aria-label="Filter by category">
              {["all", ...categories].map((c) => {
                const count = c === "all" ? services.length : services.filter((s) => s.category.trim().toLowerCase() === c).length;
                const active = category === c;
                return (
                  <button
                    key={c}
                    type="button"
                    onClick={() => setCategory(c)}
                    aria-pressed={active}
                    className={cn(
                      "inline-flex h-8 items-center gap-1.5 rounded-pill border px-3.5 text-[13px] font-medium transition-colors",
                      active ? "border-accent bg-accent text-white" : "border-line bg-card text-ink hover:border-accent/40"
                    )}
                  >
                    {c === "all" ? "All" : titleCase(c)}
                    <span className={cn("text-2xs tabular", active ? "text-white/70" : "text-taupe")}>{count}</span>
                  </button>
                );
              })}
            </div>
            <SearchInput label="Search services" value={query} onChange={setQuery} className="md:ml-auto md:w-64" />
          </div>

          {grouped.length === 0 ? (
            <EmptyState icon={Scissors} title="No services match" description="Try a different search or category." compact />
          ) : (
            <div className="space-y-6">
              {grouped.map(([cat, list]) => (
                <section key={cat} className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
                  <header className="flex items-baseline justify-between border-b border-hairline bg-surface/50 px-5 py-3">
                    <h2 className="font-serif text-xl font-semibold text-ink">{titleCase(cat)}</h2>
                    <span className="text-xs text-taupe">{list.length} {list.length === 1 ? "service" : "services"}</span>
                  </header>
                  <ul className="divide-y divide-hairline">
                    {list.map((s) => {
                      const count = bookingCount.get(s.id) ?? 0;
                      return (
                        <li key={s.id} className="group flex flex-col gap-3 px-5 py-4 transition-colors hover:bg-surface/40 sm:flex-row sm:items-center">
                          <div className="min-w-0 flex-1">
                            <p className="font-medium text-ink">{s.name} {s.archived && <Badge variant="neutral">Archived</Badge>}</p>
                            {s.description && <p className="mt-0.5 line-clamp-2 text-[13px] text-taupe">{s.description}</p>}
                            {s.options.length > 0 && (
                              <p className="mt-0.5 break-words text-[13px] text-ink">
                                {s.options.map((o) => `${o.name} ${formatCurrency(o.price)}, ${o.duration_minutes} min`).join(" · ")}
                              </p>
                            )}
                            <p className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-taupe">
                              <span className="inline-flex items-center gap-1"><Clock3 className="h-3.5 w-3.5" aria-hidden /> {s.options.length > 0 && "from "}{s.duration_minutes} min</span>
                              <span>{count > 0 ? `Booked ${count}× in the last 90 days` : "No bookings in the last 90 days"}</span>
                            </p>
                          </div>
                          <p className="font-serif text-2xl font-semibold text-ink sm:w-40 sm:text-right">{s.options.length > 0 && <span className="font-sans text-xs font-normal text-taupe">from </span>}{formatCurrency(s.price)}</p>
                          <div className="flex gap-1">
                            <Button variant="ghost" size="sm" onClick={() => openEdit(s)}>
                              <Pencil className="h-3.5 w-3.5" aria-hidden /> Edit
                            </Button>
                            <Button variant="ghost" size="sm" loading={archiving === s.id} onClick={() => setArchived(s, !s.archived)}>
                              {s.archived ? <ArchiveRestore className="h-3.5 w-3.5" aria-hidden /> : <Archive className="h-3.5 w-3.5" aria-hidden />} {s.archived ? "Restore" : "Archive"}
                            </Button>
                            <Button variant="danger-ghost" size="sm" onClick={() => setDeleting(s)} aria-label={`Delete ${s.name}`}>
                              <Trash2 className="h-3.5 w-3.5" aria-hidden />
                            </Button>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                </section>
              ))}
            </div>
          )}
        </>
      )}

      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editingId ? "Edit service" : "Add service"}
        description="Clients see the name, description, length and price when they book."
        footer={
          <>
            <Button variant="secondary" onClick={() => setFormOpen(false)} disabled={saving}>Cancel</Button>
            <Button type="submit" form="service-form" loading={saving}>{editingId ? "Save changes" : "Add service"}</Button>
          </>
        }
      >
        <form id="service-form" onSubmit={handleSubmit} noValidate className="space-y-4">
          <Field label="Service name" htmlFor="svc-name" error={formErrors.name}>
            <Input id="svc-name" value={form.name} aria-invalid={!!formErrors.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Haircut & blow-dry" />
          </Field>
          <Field label="Category" htmlFor="svc-category" error={formErrors.category} hint="Pick an existing category or type a new one.">
            <Input id="svc-category" list="svc-categories" value={form.category} aria-invalid={!!formErrors.category} onChange={(e) => setForm({ ...form, category: e.target.value })} placeholder="e.g. hair" />
            <datalist id="svc-categories">
              {categories.map((c) => (
                <option key={c} value={c} />
              ))}
            </datalist>
          </Field>
          {form.options.length > 0 ? (
            <OptionsEditor options={form.options} onChange={changeOptions} error={formErrors.options} />
          ) : (
            <>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Price (Rs.)" htmlFor="svc-price" error={formErrors.price}>
                <Input id="svc-price" type="number" inputMode="decimal" min={0} step="50" value={form.price} aria-invalid={!!formErrors.price} onChange={(e) => setForm({ ...form, price: e.target.value })} placeholder="2500" />
              </Field>
              <Field label="Length (minutes)" htmlFor="svc-duration" error={formErrors.duration_minutes}>
                <Input id="svc-duration" type="number" inputMode="numeric" min={5} step="5" value={form.duration_minutes} aria-invalid={!!formErrors.duration_minutes} onChange={(e) => setForm({ ...form, duration_minutes: e.target.value })} placeholder="45" />
              </Field>
            </div>
            <div className="-mt-1 flex flex-wrap gap-1.5" aria-label="Common lengths">
              {DURATION_PRESETS.map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setForm({ ...form, duration_minutes: String(d) })}
                  className={cn(
                    "rounded-pill border px-2.5 py-0.5 font-mono text-xs transition-colors",
                    form.duration_minutes === String(d) ? "border-accent bg-accent-light text-accent" : "border-line text-taupe hover:border-accent/40 hover:text-ink"
                  )}
                >
                  {d} min
                </button>
              ))}
            </div>
            <Button type="button" variant="ghost" size="sm" onClick={addOptions}>
              <Plus className="h-3.5 w-3.5" aria-hidden /> Add price options, such as short and long hair
            </Button>
            </>
          )}
          <Field label="Description" htmlFor="svc-desc" optional>
            <Textarea id="svc-desc" rows={3} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} placeholder="What's included, products used, who it's for…" />
          </Field>
        </form>
      </Modal>

      <ConfirmDialog
        open={deleting !== null}
        title={`Delete ${deleting?.name ?? "this service"}?`}
        description="It will be removed from your menu and can no longer be booked. Services that already have bookings can't be deleted; archive them instead."
        confirmLabel="Delete service"
        loading={deleteBusy}
        onConfirm={handleDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  );
}
