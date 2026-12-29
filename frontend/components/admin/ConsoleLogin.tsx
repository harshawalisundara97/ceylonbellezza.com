"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowLeft, Lock, Mail } from "lucide-react";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Field from "@/components/ui/Field";
import SmartImage from "@/components/ui/SmartImage";

interface ConsoleLoginProps {
  eyebrow: string;
  title: string;
  subtitle: string;
  imageSrc: string;
  imageAlt: string;
  quote: string;
  forgotHref: string;
  onLogin: (email: string, password: string) => Promise<void>;
  errorMessage: (err: unknown) => string;
}

/** Split-screen sign-in used by the salon console and platform console. */
export default function ConsoleLogin({ eyebrow, title, subtitle, imageSrc, imageAlt, quote, forgotHref, onLogin, errorMessage }: ConsoleLoginProps) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await onLogin(email, password);
    } catch (err) {
      setError(errorMessage(err));
      setSubmitting(false);
    }
  }

  return (
    <main className="grid min-h-screen bg-bg lg:grid-cols-[1.05fr_1fr]">
      <section className="relative hidden overflow-hidden bg-forest lg:block">
        <SmartImage src={imageSrc} alt={imageAlt} className="absolute inset-0 h-full w-full" eager />
        <div className="absolute inset-0 bg-gradient-to-t from-forest via-forest/55 to-forest/10" aria-hidden />
        <div className="relative flex h-full flex-col justify-between p-12 text-white">
          <Link href="/" className="font-serif text-3xl font-semibold leading-none">
            Ceylon <span className="italic text-champagne">Bellezza</span>
          </Link>
          <div className="max-w-md">
            <span className="mb-5 block h-px w-14 bg-champagne" aria-hidden />
            <p className="font-serif text-[2.1rem] font-medium italic leading-[1.15] text-white/95">{quote}</p>
          </div>
        </div>
      </section>

      <section className="flex items-center justify-center px-6 py-12">
        <div className="w-full max-w-[380px]">
          <Link href="/" className="mb-10 inline-flex items-center gap-1.5 text-[13px] text-taupe transition-colors hover:text-ink">
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden /> Back to Ceylon Bellezza
          </Link>
          <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne-dark">{eyebrow}</p>
          <h1 className="mt-2 font-serif text-[2.5rem] font-semibold leading-none text-ink">{title}</h1>
          <p className="mt-3 text-sm text-taupe">{subtitle}</p>

          <form className="mt-8 space-y-4" onSubmit={handleSubmit} noValidate={false}>
            {error && (
              <div className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-sm text-danger" role="alert">
                {error}
              </div>
            )}
            <Field label="Email" htmlFor="login-email">
              <div className="relative">
                <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-taupe" aria-hidden />
                <Input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="h-11 pl-9"
                  placeholder="you@salon.lk"
                />
              </div>
            </Field>
            <Field label="Password" htmlFor="login-password">
              <div className="relative">
                <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-taupe" aria-hidden />
                <Input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="h-11 pl-9"
                />
              </div>
            </Field>
            <Button type="submit" size="lg" loading={submitting} className="mt-2 w-full">
              {submitting ? "Signing in…" : "Sign in"}
            </Button>
            <p className="text-center text-sm">
              <Link href={forgotHref} className="text-taupe underline underline-offset-4 transition-colors hover:text-ink">Forgot your password?</Link>
            </p>
          </form>
        </div>
      </section>
    </main>
  );
}
