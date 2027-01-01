"use client";

import { useState } from "react";
import Button from "@/components/ui/Button";
import Card, { CardHeader } from "@/components/ui/Card";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import { PageHeader } from "@/components/ui/PageHeading";
import { useToast } from "@/components/ui/Toast";
import type { SignInResult } from "@/lib/session";

interface AccountPanelProps {
  request: <T>(path: string, options?: RequestInit) => Promise<T>;
  saveToken: (token: string) => void;
  onPasswordChanged: () => void;
  onSignedOut: () => void;
  children?: React.ReactNode;
}

const EMPTY = { current: "", next: "", repeat: "" };

/** Password and session settings, the same for salon owners and operators. */
export default function AccountPanel({ request, saveToken, onPasswordChanged, onSignedOut, children }: AccountPanelProps) {
  const { showToast } = useToast();
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [ending, setEnding] = useState(false);

  async function changePassword(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (form.next !== form.repeat) return setError("The two new passwords are different.");
    setSaving(true);
    try {
      const session = await request<SignInResult>("/auth/password", {
        method: "POST",
        body: JSON.stringify({ current_password: form.current, new_password: form.next }),
      });
      saveToken(session.access_token);
      setForm(EMPTY);
      showToast("Password changed", "success");
      onPasswordChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "We couldn't change your password. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  async function signOutEverywhere() {
    setEnding(true);
    try {
      await request("/auth/end-sessions", { method: "POST" });
      onSignedOut();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "That didn't work. Please try again.", "error");
      setEnding(false);
      setConfirming(false);
    }
  }

  return (
    <div className="max-w-xl space-y-6">
      <PageHeader eyebrow="You" title="Password and sign-in" description="If you were given a temporary password, choose your own here before you start." />

      {children}

      <Card>
        <CardHeader title="Change password" description="Other devices signed in to this account will be signed out." />
        <form className="mt-5 space-y-4" onSubmit={changePassword}>
          {error && <p className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{error}</p>}
          <Field label="Current password" htmlFor="current-password">
            <Input id="current-password" type="password" autoComplete="current-password" required value={form.current} onChange={(e) => setForm({ ...form, current: e.target.value })} />
          </Field>
          <Field label="New password (12 characters or more)" htmlFor="new-password">
            <Input id="new-password" type="password" autoComplete="new-password" required minLength={12} value={form.next} onChange={(e) => setForm({ ...form, next: e.target.value })} />
          </Field>
          <Field label="New password again" htmlFor="repeat-password">
            <Input id="repeat-password" type="password" autoComplete="new-password" required value={form.repeat} onChange={(e) => setForm({ ...form, repeat: e.target.value })} />
          </Field>
          <Button type="submit" loading={saving}>Change password</Button>
        </form>
      </Card>

      <Card>
        <CardHeader title="Sign out everywhere" description="Use this if you lost a phone or left a shared computer signed in." />
        <Button variant="secondary" className="mt-4" onClick={() => setConfirming(true)}>Sign out on all devices</Button>
      </Card>

      <ConfirmDialog
        open={confirming}
        title="Sign out on all devices?"
        description="You will be signed out here too, and can sign in again."
        confirmLabel="Sign out everywhere"
        cancelLabel="Stay signed in"
        loading={ending}
        onConfirm={signOutEverywhere}
        onCancel={() => setConfirming(false)}
      />
    </div>
  );
}
