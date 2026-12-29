"use client";

import Link from "next/link";
import { useState } from "react";
import { AccountKind, LOGIN_PATH, resetPassword } from "@/lib/passwordApi";
import Button from "@/components/ui/Button";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import { useT } from "@/lib/i18n/client";

/** The code from the email is after the # in the address, so it never reaches the site's server. */
export default function ResetPasswordForm() {
  const t = useT();
  const [password, setPassword] = useState("");
  const [repeat, setRepeat] = useState("");
  const [done, setDone] = useState<AccountKind | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    if (password !== repeat) return setError(t("The two passwords are different."));
    setBusy(true);
    try {
      setDone((await resetPassword(window.location.hash.slice(1), password)).account);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("Something went wrong. Please try again."));
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <div className="mt-5 space-y-5" role="status">
        <p className="text-taupe">{t("Your password is changed, and every device has been signed out.")}</p>
        <Link href={LOGIN_PATH[done]} className="inline-flex h-12 items-center rounded-md bg-accent px-6 text-[15px] font-semibold text-white shadow-xs transition-colors hover:bg-accent/90">{t("Sign in")}</Link>
      </div>
    );
  }

  return (
    <>
      <form className="mt-5 space-y-4" onSubmit={handleSubmit}>
        {error && <p className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{t(error)}</p>}
        <Field label={t("New password (12 characters or more)")} htmlFor="reset-password">
          <Input id="reset-password" type="password" autoComplete="new-password" required minLength={12} value={password} onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <Field label={t("New password again")} htmlFor="reset-repeat">
          <Input id="reset-repeat" type="password" autoComplete="new-password" required value={repeat} onChange={(e) => setRepeat(e.target.value)} />
        </Field>
        <Button type="submit" size="lg" className="w-full" loading={busy}>{t("Save new password")}</Button>
      </form>
      <p className="mt-6 text-sm">
        <Link href="/forgot-password" className="text-accent underline underline-offset-4">{t("Ask for a new link")}</Link>
      </p>
    </>
  );
}
