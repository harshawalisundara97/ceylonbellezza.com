"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Archive, ArchiveRestore, CalendarClock, Clock3, Pencil, Plus, Trash2, UserRound, UsersRound, CheckCheck } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { AdminService, Availability, DashboardBooking, StaffMember, calendarBlocks, fetchStaffBookings } from "@/lib/adminData";
import { fetchOverview, Overview } from "@/lib/reports";
import { addDays, weekday, formatDate, formatTime, startOfDay } from "@/lib/salonTime";
import { PageHeader } from "@/components/ui/PageHeading";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Textarea from "@/components/ui/Textarea";
import Field from "@/components/ui/Field";
import Modal from "@/components/ui/Modal";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import Badge from "@/components/ui/Badge";
import Avatar from "@/components/ui/Avatar";
import StatusBadge from "@/components/ui/StatusBadge";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import Tabs from "@/components/ui/Tabs";
import Card from "@/components/ui/Card";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";
import { WEEKDAYS as DAY_LONG } from "@/lib/weekdays";
import TimeOffEditor from "@/components/admin/TimeOffEditor";
import StaffAvailabilityEditor from "@/components/admin/StaffAvailabilityEditor";

const EMPTY_FORM = { name: "", photo_url: "", bio: "", service_ids: [] as string[] };
const DAY_SHORT = ["M", "T", "W", "T", "F", "S", "S"];

function WeekDots({ hours }: { hours: Availability[] }) {
  const working = new Set(hours.map((h) => h.day_of_week));
  return (
    <div className="flex gap-1" role="img" aria-label={`Works ${DAY_LONG.filter((_, i) => working.has(i)).join(", ") || "no set days"}`}>
      {DAY_SHORT.map((d, i) => (
        <span
          key={i}
          className={cn(
            "flex h-6 w-6 items-center justify-center rounded-full text-[10px] font-semibold",
            working.has(i) ? "bg-accent text-white" : "bg-surface text-taupe/70"
          )}
          aria-hidden
        >
          {d}
        </span>
      ))}
    </div>
  );
}

export default function StaffPage() {
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [today, setToday] = useState<DashboardBooking[]>([]);
  const [loads, setLoads] = useState<Overview["team"]>([]);
  const [history, setHistory] = useState<DashboardBooking[] | null>(null);
  const [services, setServices] = useState<AdminService[]>([]);
  const [hours, setHours] = useState<Map<string, Availability[]>>(new Map());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formOpen, setFormOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState<StaffMember | null>(null);
  const [archiving, setArchiving] = useState<string | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [profile, setProfile] = useState<StaffMember | null>(null);
  const [activeTab, setActiveTab] = useState("team");
  const { showToast } = useToast();

  const loadStaff = useCallback(async () => {
    const data = await adminFetch<StaffMember[]>("/dashboard/staff");
    setStaff(data);
    const all = await Promise.all(
      data.map((s) => adminFetch<Availability[]>(`/dashboard/staff/${s.id}/availability`).catch(() => [] as Availability[]))
    );
    setHours(new Map(data.map((s, i) => [s.id, all[i]])));
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      await Promise.all([
        loadStaff(),
        fetchOverview().then((overview) => {
          setToday(overview.today);
          setLoads(overview.team);
        }),
        adminFetch<AdminService[]>("/dashboard/services").then(setServices),
      ]);
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Couldn't load your team. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
  }, [loadStaff]);

  useEffect(() => {
    load();
  }, [load]);

  // The setup checklist links straight to the hours.
  useEffect(() => {
    if (new URLSearchParams(window.location.search).get("tab") === "hours") setActiveTab("hours");
  }, []);

  const statsFor = (id: string) => {
    const load = loads.find((l) => l.staff_id === id);
    return { week: load?.week ?? 0, completed30: load?.completed_30 ?? 0, today: today.flatMap(calendarBlocks).filter((b) => b.staff_id === id) };
  };

  const profileId = profile?.id;
  useEffect(() => {
    setHistory(null);
    if (!profileId) return;
    let current = true;
    fetchStaffBookings(profileId)
      .then((found) => current && setHistory(found))
      .catch(() => current && showToast("Couldn't load the booking history. Try again.", "error"));
    return () => {
      current = false;
    };
  }, [profileId, showToast]);

  function openCreate() {
    setEditingId(null);
    setForm({ ...EMPTY_FORM, service_ids: services.filter((s) => !s.archived).map((s) => s.id) });
    setFormOpen(true);
  }

  function openEdit(member: StaffMember) {
    setEditingId(member.id);
    setForm({ name: member.name, photo_url: member.photo_url ?? "", bio: member.bio, service_ids: member.service_ids });
    setProfile(null);
    setFormOpen(true);
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    const payload = { name: form.name.trim(), photo_url: form.photo_url.trim() || null, bio: form.bio.trim(), service_ids: form.service_ids };
    try {
      if (editingId) {
        await adminFetch(`/dashboard/staff/${editingId}`, { method: "PATCH", body: JSON.stringify(payload) });
      } else {
        await adminFetch("/dashboard/staff", { method: "POST", body: JSON.stringify(payload) });
      }
      setFormOpen(false);
      await loadStaff();
      showToast(editingId ? `${payload.name} updated` : `${payload.name} added to your team`, "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't save this team member. Try again.", "error");
    } finally {
      setSaving(false);
    }
  }

  async function setArchived(item: StaffMember, archived: boolean) {
    setArchiving(item.id);
    try {
      await adminFetch(`/dashboard/staff/${item.id}/archived`, { method: "PUT", body: JSON.stringify({ archived }) });
      await loadStaff();
      showToast(archived ? `${item.name} archived. Clients no longer see them.` : `${item.name} is back`, "success");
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
      await adminFetch<void>(`/dashboard/staff/${deleting.id}`, { method: "DELETE" });
      showToast(`${deleting.name} removed from your team`, "success");
      setDeleting(null);
      await loadStaff();
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't remove this team member. Try again.", "error");
      setDeleting(null);
    } finally {
      setDeleteBusy(false);
    }
  }

  const profileStats = profile ? statsFor(profile.id) : null;
  const profileHours = profile ? (hours.get(profile.id) ?? []).slice().sort((a, b) => a.day_of_week - b.day_of_week) : [];
  const todayIdx = weekday(new Date());

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Your salon"
        title="Team"
        description="The people clients can book with. Profiles appear on your public salon page."
        actions={
          <Button onClick={openCreate}>
            <Plus className="h-4 w-4" aria-hidden /> Add team member
          </Button>
        }
      />

      <Tabs
        tabs={[
          { key: "team", label: "Team members", count: staff.filter((s) => !s.archived).length },
          { key: "hours", label: "Hours" },
          { key: "time-off", label: "Time off" },
        ]}
        activeKey={activeTab}
        onChange={setActiveTab}
      />

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : loading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-64 rounded-lg" />
          ))}
        </div>
      ) : activeTab === "hours" ? (
        <StaffAvailabilityEditor
          staff={staff.filter((s) => !s.archived)}
          onSaved={(staffId, list) => setHours((prev) => new Map(prev).set(staffId, list))}
        />
      ) : activeTab === "time-off" ? (
        <TimeOffEditor staff={staff} />
      ) : staff.length === 0 ? (
        <EmptyState
          icon={UsersRound}
          title="Add your first team member"
          description="Clients choose who they'd like to book with. Add each stylist or therapist with a short bio."
          action={<Button onClick={openCreate}><Plus className="h-4 w-4" aria-hidden /> Add team member</Button>}
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {[...staff].sort((a, b) => Number(a.archived) - Number(b.archived)).map((member) => {
            const s = statsFor(member.id);
            const h = hours.get(member.id) ?? [];
            const todayHours = h.find((x) => x.day_of_week === todayIdx);
            return (
              <Card key={member.id} padding={false} className="group flex flex-col overflow-hidden">
                <div className="flex items-start gap-4 p-5">
                  <Avatar name={member.name} src={member.photo_url} size="xl" />
                  <div className="min-w-0 flex-1 pt-1">
                    <h2 className="truncate font-serif text-2xl font-semibold leading-tight text-ink">{member.name}</h2>
                    {member.archived && <Badge variant="neutral">Archived</Badge>}
                    <p className="mt-1 line-clamp-2 text-[13px] leading-relaxed text-taupe">{member.bio || "No bio yet."}</p>
                  </div>
                </div>
                <div className="grid grid-cols-2 border-y border-hairline bg-surface/50">
                  <div className="border-r border-hairline px-5 py-3">
                    <p className="font-serif text-2xl font-semibold leading-none text-ink">{s.week}</p>
                    <p className="mt-1 text-xs text-taupe">Booked next 7 days</p>
                  </div>
                  <div className="px-5 py-3">
                    <p className="font-serif text-2xl font-semibold leading-none text-ink">{s.completed30}</p>
                    <p className="mt-1 text-xs text-taupe">Completed, last 30 days</p>
                  </div>
                </div>
                <div className="flex items-center justify-between gap-3 px-5 py-3.5">
                  <WeekDots hours={h} />
                  <p className="whitespace-nowrap text-right text-xs text-taupe">
                    {h.length === 0 ? "Follows salon hours" : todayHours ? (
                      <>Today <span className="font-mono text-ink">{todayHours.start_time}–{todayHours.end_time}</span></>
                    ) : "Off today"}
                  </p>
                </div>
                <div className="mt-auto flex items-center gap-1 border-t border-hairline px-3 py-2">
                  <Button variant="ghost" size="sm" onClick={() => setProfile(member)}>
                    <UserRound className="h-3.5 w-3.5" aria-hidden /> View profile
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => openEdit(member)}>
                    <Pencil className="h-3.5 w-3.5" aria-hidden /> Edit
                  </Button>
                  <Button variant="ghost" size="sm" loading={archiving === member.id} onClick={() => setArchived(member, !member.archived)}>
                    {member.archived ? <ArchiveRestore className="h-3.5 w-3.5" aria-hidden /> : <Archive className="h-3.5 w-3.5" aria-hidden />} {member.archived ? "Restore" : "Archive"}
                  </Button>
                  <Button variant="danger-ghost" size="sm" className="ml-auto" onClick={() => setDeleting(member)} aria-label={`Remove ${member.name}`}>
                    <Trash2 className="h-3.5 w-3.5" aria-hidden />
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      )}

      {/* Add / edit */}
      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title={editingId ? "Edit team member" : "Add team member"}
        description="Shown to clients on your public page and when booking."
        footer={
          <>
            <Button variant="secondary" onClick={() => setFormOpen(false)} disabled={saving}>Cancel</Button>
            <Button type="submit" form="staff-form" loading={saving}>{editingId ? "Save changes" : "Add team member"}</Button>
          </>
        }
      >
        <form id="staff-form" onSubmit={handleSubmit} className="space-y-4">
          <div className="flex items-center gap-4 rounded-md bg-surface/70 p-3">
            <Avatar name={form.name || "New member"} src={form.photo_url || null} size="lg" key={form.photo_url} />
            <p className="text-[13px] text-taupe">Preview. Without a photo, clients see initials.</p>
          </div>
          <Field label="Name" htmlFor="staff-name">
            <Input id="staff-name" required maxLength={150} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. Nadeesha Perera" />
          </Field>
          {services.length > 0 && (
            <fieldset>
              <legend className="text-[13px] font-medium text-ink">Services they perform</legend>
              <p className="mt-0.5 text-xs text-taupe">Clients can only book them for these.</p>
              <div className="mt-2 grid max-h-48 gap-x-4 gap-y-1 overflow-y-auto rounded-md border border-line/70 p-3 scrollbar-thin sm:grid-cols-2">
                {services.filter((s) => !s.archived).map((s) => (
                  <label key={s.id} className="flex cursor-pointer items-center gap-2.5 py-1 text-sm text-ink">
                    <input
                      type="checkbox"
                      className="h-4 w-4 accent-accent"
                      checked={form.service_ids.includes(s.id)}
                      onChange={(e) =>
                        setForm({
                          ...form,
                          service_ids: e.target.checked ? [...form.service_ids, s.id] : form.service_ids.filter((id) => id !== s.id),
                        })
                      }
                    />
                    {s.name}
                  </label>
                ))}
              </div>
              {form.service_ids.length === 0 && <p className="mt-1.5 text-xs text-warning">With no services chosen, clients can&rsquo;t book this person.</p>}
            </fieldset>
          )}
          <Field label="Photo URL" htmlFor="staff-photo" optional hint="Link to a square portrait, or a path like /images/team/name.jpg.">
            <Input id="staff-photo" maxLength={500} value={form.photo_url} onChange={(e) => setForm({ ...form, photo_url: e.target.value })} placeholder="https://…" />
          </Field>
          <Field label="Bio" htmlFor="staff-bio" optional hint={`${form.bio.length}/1000`}>
            <Textarea id="staff-bio" maxLength={1000} rows={4} value={form.bio} onChange={(e) => setForm({ ...form, bio: e.target.value })} placeholder="Specialities, experience, what clients love about them…" />
          </Field>
        </form>
      </Modal>

      {/* Profile */}
      <Modal
        open={profile !== null}
        onClose={() => setProfile(null)}
        size="lg"
        title="Team member"
        footer={
          profile && (
            <>
              <Button variant="secondary" onClick={() => setProfile(null)}>Close</Button>
              <Button onClick={() => openEdit(profile)}><Pencil className="h-4 w-4" aria-hidden /> Edit profile</Button>
            </>
          )
        }
      >
        {profile && profileStats && (
          <div className="space-y-6">
            <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
              <Avatar name={profile.name} src={profile.photo_url} size="xl" className="h-24 w-24 text-2xl" />
              <div className="min-w-0">
                <h3 className="font-serif text-3xl font-semibold leading-tight text-ink">{profile.name}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-taupe">{profile.bio || "No bio yet."}</p>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="rounded-md border border-line/70 p-4">
                <p className="flex items-center gap-1.5 text-[13px] font-semibold text-ink"><Clock3 className="h-4 w-4 text-taupe" aria-hidden /> Working hours</p>
                {profileHours.length === 0 ? (
                  <p className="mt-2 text-sm text-taupe">Not set yet. Add them on the Hours tab. Until then the salon&rsquo;s opening hours apply.</p>
                ) : (
                  <ul className="mt-2 space-y-1 text-sm">
                    {DAY_LONG.map((day, i) => {
                      const slot = profileHours.find((x) => x.day_of_week === i);
                      return (
                        <li key={day} className={cn("flex justify-between", i === todayIdx && "font-semibold")}>
                          <span className={slot ? "text-ink" : "text-taupe"}>{day}</span>
                          <span className={cn("font-mono text-[13px]", slot ? "text-ink" : "text-taupe")}>{slot ? `${slot.start_time} – ${slot.end_time}` : "Off"}</span>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
              <div className="rounded-md border border-line/70 p-4">
                <p className="flex items-center gap-1.5 text-[13px] font-semibold text-ink"><CalendarClock className="h-4 w-4 text-taupe" aria-hidden /> Today</p>
                {profileStats.today.length === 0 ? (
                  <p className="mt-2 text-sm text-taupe">No appointments today.</p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {profileStats.today.map((b) => (
                      <li key={b.key} className="flex items-center gap-2 text-sm">
                        <span className="w-11 font-mono text-[13px] text-ink">{formatTime(b.starts_at)}</span>
                        <span className="min-w-0 flex-1 truncate">{b.booking.customer_name}</span>
                        <StatusBadge status={b.booking.status} />
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>

            <div>
              <p className="flex items-center gap-1.5 text-[13px] font-semibold text-ink"><CheckCheck className="h-4 w-4 text-taupe" aria-hidden /> Booking history</p>
              {history === null ? (
                <Skeleton className="mt-2 h-24 rounded-md" />
              ) : history.length === 0 ? (
                <p className="mt-2 text-sm text-taupe">No bookings with {profile.name} yet.</p>
              ) : (
                <ul className="mt-2 max-h-64 divide-y divide-hairline overflow-y-auto rounded-md border border-line/70 scrollbar-thin">
                  {history.map((b) => (
                    <li key={b.id} className="flex items-center gap-3 px-3 py-2.5 text-sm">
                      <span className="w-28 shrink-0 text-[13px] text-taupe">
                        {formatDate(b.scheduled_at, { day: "numeric", month: "short", year: "2-digit" })} <span className="font-mono">{formatTime(b.scheduled_at)}</span>
                      </span>
                      <span className="min-w-0 flex-1 truncate">
                        <span className="font-medium text-ink">{b.customer_name}</span>
                        <span className="text-taupe"> · {b.service_name}</span>
                      </span>
                      <StatusBadge status={b.status} />
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={deleting !== null}
        title={`Remove ${deleting?.name ?? "this team member"}?`}
        description="They'll no longer appear on your public page or be bookable. Their working hours are removed too. Team members with existing bookings can't be removed."
        confirmLabel="Remove"
        loading={deleteBusy}
        onConfirm={handleDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  );
}
