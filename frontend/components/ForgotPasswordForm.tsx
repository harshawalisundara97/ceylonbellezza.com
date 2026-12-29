"use client";

import Link from "next/link";
import { useState } from "react";
import { AccountKind, askForResetLink, LOGIN_PATH } from "@/lib/passwordApi";
import Button from "@/components/ui/Button";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";
import { useT } from "@/lib/i18n/client";

export default function ForgotPasswordForm({ account }: { account: AccountKind }) {
  const t = useT();
  const [email, setEmail] = useState("");
  const [answer, setAnswer] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      setAnswer((await askForResetLink(account, email)).detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : t("Something went wrong. Please try again."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      {answer ? (
        <div className="mt-5 space-y-3 text-taupe" role="status">
          <p>{answer}</p>
          <p className="text-sm">{t("The link works for one hour. If nothing arrives, check your spam folder and the spelling of your email address, or contact Ceylon Bellezza.")}</p>
        </div>
      ) : (
        <form className="mt-5 space-y-4" onSubmit={handleSubmit}>
          <p className="text-taupe">{t("Enter the email you sign in with. We’ll send you a link to choose a new password.")}</p>
          {error && <p className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">{t(error)}</p>}
          <Field label={t("Email")} htmlFor="forgot-email">
            <Input id="forgot-email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <Button type="submit" size="lg" className="w-full" loading={busy}>{t("Send the link")}</Button>
        </form>
      )}
      <p className="mt-6 text-sm">
        <Link href={LOGIN_PATH[account]} className="text-accent underline underline-offset-4">{t("Back to sign in")}</Link>
      </p>
    </>
  );
}
