"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";
import { KeyRound, Trash2 } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { SalonRole, SignIn, StaffMember } from "@/lib/adminData";
import { getToken } from "@/lib/adminAuth";
import { readJwtClaims } from "@/lib/jwt";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import ErrorState from "@/components/ui/ErrorState";
import Field from "@/components/ui/Field";
import Input, { controlClasses } from "@/components/ui/Input";
import Modal from "@/components/ui/Modal";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";
import { cn } from "@/components/ui/cn";

const EMPTY = { email: "", password: "", access: "manager" };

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
  const [password, setPassword] = useState("");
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

  /** True when it worked. */
  async function send(key: string, method: string, path: string, body: object | undefined, done: string): Promise<boolean> {
    setBusy(key);
    try {
      await adminFetch(`/dashboard/sign-ins${path}`, { method, body: body && JSON.stringify(body) });
      showToast(done, "success");
      await load();
      return true;
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "That didn't work. Try again.", "error");
      return false;
    } finally {
      setBusy(null);
    }
  }

  async function add(event: FormEvent) {
    event.preventDefault();
    const body = { email: form.email, password: form.password, ...asRole(form.access) };
    if (await send("add", "POST", "", body, `${form.email} can now sign in`)) setForm(EMPTY);
  }

  async function reset(event: FormEvent) {
    event.preventDefault();
    if (!resetting) return;
    if (await send("reset", "PUT", `/${resetting.id}/password`, { password }, "New temporary password saved")) setResetting(null);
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
          <Field label="Temporary password" htmlFor="sign-in-password" hint="12 characters or more. Tell them yourself: we don't email it. They choose their own when they first sign in.">
            <Input id="sign-in-password" required minLength={12} autoComplete="off" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} />
          </Field>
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
                    <Button variant="ghost" size="sm" onClick={() => { setPassword(""); setResetting(account); }} aria-label={`New temporary password for ${account.email}`}>
                      <KeyRound className="h-3.5 w-3.5" aria-hidden />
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

      <Modal
        open={resetting !== null}
        onClose={() => setResetting(null)}
        title="New temporary password"
        description={`${resetting?.email ?? ""} will be signed out everywhere and has to choose their own password next time.`}
        footer={
          <>
            <Button variant="secondary" onClick={() => setResetting(null)}>Cancel</Button>
            <Button type="submit" form="reset-form" loading={busy === "reset"}>Save password</Button>
          </>
        }
      >
        <form id="reset-form" onSubmit={reset}>
          <Field label="Temporary password (12 characters or more)" htmlFor="reset-password">
            <Input id="reset-password" required minLength={12} autoComplete="off" value={password} onChange={(e) => setPassword(e.target.value)} />
          </Field>
        </form>
      </Modal>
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
