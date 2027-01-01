"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Building2, CircleCheck, CirclePause, ExternalLink, Inbox, Mail, MapPin, Plus, Settings2 } from "lucide-react";
import { platformFetch, PlatformApiError } from "@/lib/platformApi";
import { PageHeader } from "@/components/ui/PageHeading";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Field from "@/components/ui/Field";
import Modal from "@/components/ui/Modal";
import StatCard from "@/components/ui/StatCard";
import SearchInput from "@/components/ui/SearchInput";
import SegmentedControl from "@/components/ui/SegmentedControl";
import StatusBadge from "@/components/ui/StatusBadge";
import Badge from "@/components/ui/Badge";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";
import type { SetupStepName } from "@/lib/adminData";
import InvitationModal, { Invitation } from "@/components/admin/InvitationModal";
import SalonDetailsFields, { EMPTY_SALON_DETAILS, SalonDetails, salonDetailsPayload } from "@/components/platform/SalonDetailsFields";

type ModuleKey = "gallery" | "booking" | "contact_form";

interface Salon {
  id: string;
  slug: string;
  name: string;
  category: string;
  address: string;
  city: string;
  latitude: number | null;
  longitude: number | null;
  status: string;
  enabled_modules: Record<ModuleKey, boolean>;
  template_settings: Record<string, unknown>;
}

interface Lead {
  id: string;
  status: string;
}

const MODULES: { key: ModuleKey; label: string; description: string }[] = [
  { key: "booking", label: "Online booking", description: "Clients can book appointments from the salon page." },
  { key: "gallery", label: "Gallery", description: "Show the salon's photo gallery." },
  { key: "contact_form", label: "Contact details", description: "Show the salon's contact details on its page." },
];

const CATEGORY_LABEL: Record<string, string> = { mens: "Men's", womens: "Women's", unisex: "Unisex" };

type StatusFilter = "all" | "active" | "suspended" | "stuck";

interface StuckSalon {
  salon_id: string;
  missing: SetupStepName[];
}

const MISSING_LABEL: Record<SetupStepName, string> = { profile: "phone number", services: "services", hours: "opening hours", team: "team" };

function Toggle({ checked, onChange, label, busy }: { checked: boolean; onChange: () => void; label: string; busy?: boolean }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={busy}
      onClick={onChange}
      className={cn(
        "relative inline-flex h-6 w-11 shrink-0 items-center rounded-pill transition-colors disabled:opacity-60",
        checked ? "bg-accent" : "bg-line"
      )}
    >
      <span className={cn("inline-block h-5 w-5 rounded-full bg-white shadow-xs transition-transform", checked ? "translate-x-[22px]" : "translate-x-0.5")} />
    </button>
  );
}

export default function PlatformSalonsPage() {
  const [salons, setSalons] = useState<Salon[]>([]);
  const [stuck, setStuck] = useState<Map<string, SetupStepName[]>>(new Map());
  const [pendingLeads, setPendingLeads] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<StatusFilter>("all");
  const [managing, setManaging] = useState<Salon | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [confirmSuspend, setConfirmSuspend] = useState(false);
  const [erasing, setErasing] = useState<Salon | null>(null);
  const [typedName, setTypedName] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [details, setDetails] = useState<SalonDetails>(EMPTY_SALON_DETAILS);
  const [slugTouched, setSlugTouched] = useState(false);
  const [owner, setOwner] = useState("");
  const [invited, setInvited] = useState<(Invitation & { email: string; salonName: string }) | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const { showToast } = useToast();

  const loadStuck = useCallback(async () => {
    const rows = await platformFetch<StuckSalon[]>("/admin/salons/setup");
    setStuck(new Map(rows.map((row) => [row.salon_id, row.missing])));
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [data, leads] = await Promise.all([
        platformFetch<Salon[]>("/admin/salons"),
        platformFetch<Lead[]>("/admin/leads").catch(() => [] as Lead[]),
        loadStuck(),
      ]);
      setSalons(data);
      setPendingLeads(leads.filter((l) => l.status === "pending").length);
    } catch (err) {
      setError(err instanceof PlatformApiError ? err.message : "Couldn't load salons. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
  }, [loadStuck]);

  useEffect(() => {
    load();
  }, [load]);

  async function erase(event: FormEvent) {
    event.preventDefault();
    if (!erasing) return;
    setBusy("erase");
    try {
      await platformFetch<void>(`/admin/salons/${erasing.id}/erase`, { method: "POST", body: JSON.stringify({ name: typedName }) });
      setSalons((prev) => prev.filter((s) => s.id !== erasing.id));
      showToast(`${erasing.name} is deleted`, "success");
      setErasing(null);
    } catch (err) {
      showToast(err instanceof PlatformApiError ? err.message : "Couldn't delete the salon. Try again.", "error");
    } finally {
      setBusy(null);
    }
  }

  const counts = useMemo(
    () => ({
      all: salons.length,
      active: salons.filter((s) => s.status === "active").length,
      suspended: salons.filter((s) => s.status !== "active").length,
      cities: new Set(salons.map((s) => s.city.trim().toLowerCase())).size,
    }),
    [salons]
  );

  const visible = useMemo(() => {
    const q = query.trim().toLowerCase();
    return salons
      .filter((s) => {
        if (statusFilter === "all") return true;
        if (statusFilter === "stuck") return stuck.has(s.id);
        return (s.status === "active") === (statusFilter === "active");
      })
      .filter((s) => !q || `${s.name} ${s.slug} ${s.city} ${s.address}`.toLowerCase().includes(q))
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [salons, query, statusFilter, stuck]);

  function replace(updated: Salon) {
    setSalons((prev) => prev.map((s) => (s.id === updated.id ? updated : s)));
    setManaging((m) => (m && m.id === updated.id ? updated : m));
    loadStuck().catch(() => undefined); // the change itself is saved
  }

  async function setStatus(salon: Salon, status: "active" | "suspended") {
    setBusy("status");
    try {
      const updated = await platformFetch<Salon>(`/admin/salons/${salon.id}/status`, { method: "PATCH", body: JSON.stringify({ status }) });
      replace(updated);
      showToast(status === "active" ? `${salon.name} is live again` : `${salon.name} suspended`, "success");
      setConfirmSuspend(false);
    } catch (err) {
      showToast(err instanceof PlatformApiError ? err.message : "Couldn't change the status. Try again.", "error");
    } finally {
      setBusy(null);
    }
  }

  async function inviteOwnerAgain(salon: Salon) {
    setBusy("invite");
    try {
      setInvited({ ...(await platformFetch<Invitation & { email: string }>(`/admin/salons/${salon.id}/invitation`, { method: "POST" })), salonName: salon.name });
      setManaging(null);
    } catch (err) {
      showToast(err instanceof PlatformApiError ? err.message : "Couldn't make a new link. Try again.", "error");
    } finally {
      setBusy(null);
    }
  }

  async function toggleModule(salon: Salon, key: ModuleKey) {
    setBusy(key);
    const next = { ...salon.enabled_modules, [key]: !salon.enabled_modules[key] };
    try {
      replace(await platformFetch<Salon>(`/admin/salons/${salon.id}/modules`, { method: "PATCH", body: JSON.stringify(next) }));
      showToast(`${MODULES.find((m) => m.key === key)?.label} ${next[key] ? "turned on" : "turned off"}`, "success");
    } catch (err) {
      showToast(err instanceof PlatformApiError ? err.message : "Couldn't update features. Try again.", "error");
    } finally {
      setBusy(null);
    }
  }

  async function handleCreate(event: React.FormEvent) {
    event.preventDefault();
    setSubmitting(true);
    try {
      const created = await platformFetch<Salon & Invitation>("/admin/salons", {
        method: "POST",
        body: JSON.stringify({ ...salonDetailsPayload(details), admin_email: owner.trim() }),
      });
      setSalons((prev) => [created, ...prev]);
      loadStuck().catch(() => undefined);
      setCreateOpen(false);
      setDetails(EMPTY_SALON_DETAILS);
      setOwner("");
      setInvited({ ...created, email: owner.trim(), salonName: created.name });
      setSlugTouched(false);
      showToast(`${created.name} created`, "success");
    } catch (err) {
      showToast(err instanceof PlatformApiError ? err.message : "Couldn't create the salon. Try again.", "error");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Marketplace"
        title="Salons"
        description="Every salon on Ceylon Bellezza. Suspend a listing or switch features on and off per salon."
        actions={<Button onClick={() => setCreateOpen(true)}><Plus className="h-4 w-4" aria-hidden /> Add salon</Button>}
      />

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : loading ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-[132px] rounded-lg" />)}
          </div>
          <Skeleton className="h-96 rounded-lg" />
        </>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard tone="forest" label="Salons listed" icon={Building2} value={counts.all} detail={`Across ${counts.cities} ${counts.cities === 1 ? "city" : "cities"}`} />
            <StatCard label="Live" icon={CircleCheck} value={counts.active} detail="Visible to clients" />
            <StatCard label="Suspended" icon={CirclePause} value={counts.suspended} detail="Hidden from search" />
            <Link href="/platform/leads" className="rounded-lg transition-transform hover:-translate-y-0.5">
              <StatCard label="Partner requests" icon={Inbox} value={pendingLeads} detail={pendingLeads ? "Waiting for review →" : "Nothing waiting"} className="h-full" />
            </Link>
          </div>

          {salons.length === 0 ? (
            <EmptyState icon={Building2} title="No salons yet" description="Add a salon yourself or approve a partner request to get started." />
          ) : (
            <section className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
              <div className="flex flex-col gap-3 border-b border-hairline p-4 sm:flex-row sm:items-center">
                <SegmentedControl<StatusFilter>
                  label="Filter salons by status"
                  size="sm"
                  value={statusFilter}
                  onChange={setStatusFilter}
                  options={[
                    { value: "all", label: "All", count: counts.all },
                    { value: "active", label: "Live", count: counts.active },
                    { value: "suspended", label: "Suspended", count: counts.suspended },
                    { value: "stuck", label: "Can't be booked", count: salons.filter((s) => stuck.has(s.id)).length },
                  ]}
                />
                <SearchInput label="Search salons" placeholder="Name, city or address" value={query} onChange={setQuery} className="sm:ml-auto sm:w-72" />
              </div>
              {visible.length === 0 ? (
                <p className="p-10 text-center text-sm text-taupe">No salons match your filters.</p>
              ) : (
                <div className="relative overflow-x-auto">
                  <table className="w-full min-w-[760px] text-left text-sm">
                    <thead>
                      <tr className="border-b border-hairline text-xs font-medium text-taupe">
                        <th className="px-5 py-3 font-medium">Salon</th>
                        <th className="px-3 py-3 font-medium">Location</th>
                        <th className="px-3 py-3 font-medium">Type</th>
                        <th className="px-3 py-3 font-medium">Features</th>
                        <th className="px-3 py-3 font-medium">Status</th>
                        <th className="px-5 py-3"><span className="sr-only">Actions</span></th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-hairline">
                      {visible.map((salon) => (
                        <tr key={salon.id} className="transition-colors hover:bg-surface/50">
                          <td className="px-5 py-3.5">
                            <p className="font-semibold text-ink">{salon.name}</p>
                            <p className="font-mono text-xs text-taupe">/{salon.slug}</p>
                          </td>
                          <td className="px-3 py-3.5">
                            <p className="text-ink">{salon.city}</p>
                            <p className="max-w-[220px] truncate text-xs text-taupe">{salon.address}</p>
                          </td>
                          <td className="px-3 py-3.5 text-ink">{CATEGORY_LABEL[salon.category] ?? salon.category}</td>
                          <td className="px-3 py-3.5">
                            <div className="flex flex-wrap gap-1">
                              {MODULES.filter((m) => salon.enabled_modules[m.key]).map((m) => (
                                <Badge key={m.key} variant="accent">{m.label}</Badge>
                              ))}
                              {MODULES.every((m) => !salon.enabled_modules[m.key]) && <span className="text-xs text-taupe">None</span>}
                            </div>
                          </td>
                          <td className="px-3 py-3.5">
                            <StatusBadge status={salon.status} />
                            {stuck.has(salon.id) && (
                              <p className="mt-1 max-w-[180px] text-xs text-danger">
                                Can&rsquo;t be booked. Missing: {stuck.get(salon.id)?.map((step) => MISSING_LABEL[step]).join(", ")}
                              </p>
                            )}
                          </td>
                          <td className="px-5 py-3.5 text-right">
                            <Button variant="secondary" size="sm" onClick={() => setManaging(salon)}>
                              <Settings2 className="h-3.5 w-3.5" aria-hidden /> Manage
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}
        </>
      )}

      {/* Manage salon */}
      <Modal
        open={managing !== null && !confirmSuspend}
        onClose={() => setManaging(null)}
        title={managing?.name}
        description={managing ? `${managing.address}, ${managing.city}` : undefined}
        footer={
          managing && (
            <>
              {managing.status === "active" ? (
                <Button variant="danger-ghost" className="sm:mr-auto" onClick={() => setConfirmSuspend(true)}>
                  <CirclePause className="h-4 w-4" aria-hidden /> Suspend salon
                </Button>
              ) : (
                <div className="flex flex-wrap gap-2 sm:mr-auto">
                  <Button variant="ghost" loading={busy === "status"} onClick={() => setStatus(managing, "active")}>
                    <CircleCheck className="h-4 w-4" aria-hidden /> Reactivate
                  </Button>
                  <Button
                    variant="danger-ghost"
                    onClick={() => {
                      setTypedName("");
                      setErasing(managing);
                      setManaging(null);
                    }}
                  >
                    Delete salon
                  </Button>
                </div>
              )}
              <Link href={`/salons/${managing.slug}`} target="_blank" className="inline-flex h-10 items-center justify-center gap-2 rounded-sm border border-line bg-card px-4 text-sm font-medium text-ink shadow-xs hover:border-accent/40">
                <ExternalLink className="h-4 w-4" aria-hidden /> Public page
              </Link>
              <Button onClick={() => setManaging(null)}>Done</Button>
            </>
          )
        }
      >
        {managing && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-3 rounded-md bg-surface/70 p-3.5 text-sm">
              <StatusBadge status={managing.status} />
              <span className="text-taupe">{CATEGORY_LABEL[managing.category] ?? managing.category}</span>
              <span className="font-mono text-xs text-taupe">/{managing.slug}</span>
              {managing.latitude !== null && managing.longitude !== null ? (
                <span className="inline-flex items-center gap-1 text-xs text-taupe"><MapPin className="h-3.5 w-3.5" aria-hidden /> On the map</span>
              ) : (
                <Badge variant="warning">No map location</Badge>
              )}
            </div>
            <div>
              <p className="text-[13px] font-semibold text-ink">Features</p>
              <ul className="mt-2 divide-y divide-hairline rounded-md border border-line/70">
                {MODULES.map((m) => (
                  <li key={m.key} className="flex items-center gap-4 px-4 py-3">
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-ink">{m.label}</p>
                      <p className="text-xs text-taupe">{m.description}</p>
                    </div>
                    <Toggle checked={managing.enabled_modules[m.key]} onChange={() => toggleModule(managing, m.key)} label={m.label} busy={busy === m.key} />
                  </li>
                ))}
              </ul>
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <p className="min-w-0 flex-1 text-xs text-taupe">Did the owner never choose a password? A new link ends the earlier one.</p>
              <Button variant="secondary" size="sm" loading={busy === "invite"} onClick={() => inviteOwnerAgain(managing)}>
                <Mail className="h-3.5 w-3.5" aria-hidden /> Invite owner again
              </Button>
            </div>
          </div>
        )}
      </Modal>

      <InvitationModal invitation={invited} title={invited ? `Sign-in for ${invited.salonName}` : ""} onClose={() => setInvited(null)} />

      <ConfirmDialog
        open={confirmSuspend}
        title={`Suspend ${managing?.name ?? "this salon"}?`}
        description="The salon disappears from search and its public page stops loading. The owner keeps their data and you can reactivate it at any time."
        confirmLabel="Suspend salon"
        loading={busy === "status"}
        onConfirm={() => managing && setStatus(managing, "suspended")}
        onCancel={() => setConfirmSuspend(false)}
      />

      <Modal
        open={erasing !== null}
        onClose={() => setErasing(null)}
        size="sm"
        title={`Delete ${erasing?.name ?? "this salon"}?`}
        description="Its page, bookings, clients, sales, team and sign-ins are removed for good. This can't be undone. The owner can download a copy first, while the salon is active."
        footer={
          <>
            <Button variant="secondary" onClick={() => setErasing(null)} disabled={busy === "erase"}>Keep it</Button>
            <Button type="submit" form="erase-salon" variant="danger" loading={busy === "erase"} disabled={typedName.trim() !== erasing?.name}>Delete salon</Button>
          </>
        }
      >
        <form id="erase-salon" onSubmit={erase}>
          <Field label="Type the salon's name" htmlFor="erase-name">
            <Input id="erase-name" autoComplete="off" value={typedName} onChange={(e) => setTypedName(e.target.value)} />
          </Field>
        </form>
      </Modal>

      {/* Add salon */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        size="lg"
        title="Add salon"
        description="Creates the listing and the owner's sign-in for the salon console."
        footer={
          <>
            <Button variant="secondary" onClick={() => setCreateOpen(false)} disabled={submitting}>Cancel</Button>
            <Button type="submit" form="create-salon" loading={submitting}>Create salon</Button>
          </>
        }
      >
        <form id="create-salon" onSubmit={handleCreate} className="space-y-6">
          <SalonDetailsFields value={details} onChange={setDetails} slugTouched={slugTouched} onSlugTouched={() => setSlugTouched(true)} idPrefix="create" />
          <div className="rounded-md border border-line/70 bg-surface/50 p-4">
            <p className="text-[13px] font-semibold text-ink">Owner sign-in</p>
            <p className="text-xs text-taupe">We email the owner a link to choose their password. You can also copy it and send it yourself.</p>
            <Field label="Owner email" htmlFor="owner-email" className="mt-3">
              <Input id="owner-email" type="email" required autoComplete="off" value={owner} onChange={(e) => setOwner(e.target.value)} />
            </Field>
          </div>
        </form>
      </Modal>
    </div>
  );
}
