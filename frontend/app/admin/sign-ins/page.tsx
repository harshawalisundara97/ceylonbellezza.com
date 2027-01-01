"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { Mail, Trash2 } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { SalonRole, SignIn, StaffMember } from "@/lib/adminData";
import { getToken } from "@/lib/adminAuth";
import { readJwtClaims } from "@/lib/jwt";
import InvitationModal, { Invitation } from "@/components/admin/InvitationModal";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Input, { controlClasses } from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";

const EMPTY = { email: "", access: "manager" };

/** One choice for role and person: "owner", "manager", or a team member's id for a stylist. */
const accessOf = (account: SignIn) => account.staff_id ?? account.role;
const asRole = (access: string): { role: SalonRole; staff_id: string | null } =>
  access === "owner" || access === "manager" ? { role: access, staff_id: null } : { role: "stylist", staff_id: access };

function AccessSelect({ id, label, value, staff, disabled, onChange }: {
  id: string; label?: string; value: string; staff: StaffMember[]; disabled?: boolean; onChange: (value: string) => void;
}) {
  return (
    <select id={id} aria-label={label} className={cn(controlClasses, "h-10")} value={value} disabled={disabled} onChange={(e) => onChange(e.target.value)}>
      <option value="owner">Owner: everything</option>
      <option value="manager">Manager: everything but sign-ins</option>
      <optgroup label="Stylist: only their own bookings">
        {staff.filter((s) => !s.archived || s.id === value).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
      </optgroup>
    </select>
  );
}

export default function SignInsPage() {
  const { showToast } = useToast();
  const [accounts, setAccounts] = useState<SignIn[] | null>(null);
  const [staff, setStaff] = useState<StaffMember[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState<string | null>(null);
  const [removing, setRemoving] = useState<SignIn | null>(null);
  const [resetting, setResetting] = useState<SignIn | null>(null);
  const [invited, setInvited] = useState<(SignIn & Invitation) | null>(null);
  const [me, setMe] = useState<unknown>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [list, team] = await Promise.all([adminFetch<SignIn[]>("/dashboard/sign-ins"), adminFetch<StaffMember[]>("/dashboard/staff")]);
      setAccounts(list);
      setStaff(team);
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Couldn't load the sign-ins. Check your connection and try again.");
    }
  }, []);

  useEffect(() => {
    setMe(readJwtClaims(getToken())?.sub ?? null);
    load();
  }, [load]);

  /** Returns the answer when it worked. Without `done`, something else tells the person. */
  async function send<T = SignIn>(key: string, method: string, path: string, body?: object, done?: string): Promise<T | null> {
    setBusy(key);
    try {
      const answer = await adminFetch<T>(`/dashboard/sign-ins${path}`, { method, body: body && JSON.stringify(body) });
      if (done) showToast(done, "success");
      await load();
      return answer;
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "That didn't work. Try again.", "error");
      return null;
    } finally {
      setBusy(null);
    }
  }

  async function add(event: FormEvent) {
    event.preventDefault();
    const added = await send<SignIn & Invitation>("add", "POST", "", { email: form.email, ...asRole(form.access) });
    if (!added) return;
    setForm(EMPTY);
    setInvited(added);
  }

  async function inviteAgain() {
    if (!resetting) return;
    const account = await send<SignIn & Invitation>("reset", "POST", `/${resetting.id}/invitation`);
    setResetting(null);
    setInvited(account);
  }

  async function remove() {
    if (!removing) return;
    await send("remove", "DELETE", `/${removing.id}`, undefined, `${removing.email} can no longer sign in`);
    setRemoving(null);
  }

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Your salon" title="Who can sign in" description="Give each person their own sign-in, with only the access they need." />
      <div className="grid items-start gap-6 lg:grid-cols-[340px_1fr]">
        <form onSubmit={add} className="space-y-4 rounded-lg border border-line/80 bg-card p-5 shadow-xs">
          <h2 className="font-serif text-2xl font-semibold text-ink">Add a sign-in</h2>
          <Field label="Email" htmlFor="sign-in-email">
            <Input id="sign-in-email" type="email" required maxLength={255} autoComplete="off" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </Field>
          <Field label="Access" htmlFor="sign-in-access">
            <AccessSelect id="sign-in-access" value={form.access} staff={staff} onChange={(access) => setForm({ ...form, access })} />
          </Field>
          <p className="text-[13px] text-taupe">They get a link by email to choose their own password. You can also copy it and send it yourself.</p>
          <Button type="submit" loading={busy === "add"}>Add sign-in</Button>
        </form>

        {error ? (
          <ErrorState message={error} onRetry={load} />
        ) : !accounts ? (
          <Skeleton className="h-64 rounded-lg" />
        ) : (
          <ul className="divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs">
            {accounts.map((account) => (
              <li key={account.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center">
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-ink">{account.email}</p>
                  {account.must_change_password && <p className="text-[13px] text-taupe">Has not chosen a password yet</p>}
                </div>
                {account.id === me ? (
                  <Badge variant="neutral">You, {account.role}</Badge>
                ) : (
                  <div className="flex items-center gap-1">
                    <AccessSelect
                      id={`access-${account.id}`} label={`Access for ${account.email}`} value={accessOf(account)} staff={staff} disabled={busy !== null}
                      onChange={(access) => send(account.id, "PUT", `/${account.id}/role`, asRole(access), "Access changed")}
                    />
                    <Button variant="ghost" size="sm" onClick={() => setResetting(account)} aria-label={`New link to choose a password for ${account.email}`}>
                      <Mail className="h-3.5 w-3.5" aria-hidden />
                    </Button>
                    <Button variant="danger-ghost" size="sm" onClick={() => setRemoving(account)} aria-label={`Remove ${account.email}`}>
                      <Trash2 className="h-3.5 w-3.5" aria-hidden />
                    </Button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>

      <InvitationModal invitation={invited} title="Invitation" onClose={() => setInvited(null)} />
      <ConfirmDialog
        open={resetting !== null}
        title={`Send ${resetting?.email ?? "them"} a new link?`}
        description="They are signed out everywhere, and their password and any earlier link stop working. With the new link they choose a password again."
        confirmLabel="Make a new link"
        loading={busy === "reset"}
        onConfirm={inviteAgain}
        onCancel={() => setResetting(null)}
      />
      <ConfirmDialog
        open={removing !== null}
        title={`Remove ${removing?.email ?? "this sign-in"}?`}
        description="They will be signed out at once. Bookings and the team page stay as they are."
        confirmLabel="Remove sign-in"
        loading={busy === "remove"}
        onConfirm={remove}
        onCancel={() => setRemoving(null)}
      />
    </div>
  );
}
