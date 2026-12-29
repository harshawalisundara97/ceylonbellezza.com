"use client";

import { AlertTriangle, RotateCw } from "lucide-react";
import { useT } from "@/lib/i18n/client";

export default function Error({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const t = useT();
  return (
    <main className="flex min-h-[60vh] flex-col items-center justify-center px-6 py-20 text-center">
      <span className="flex h-14 w-14 items-center justify-center rounded-full bg-danger-light text-danger">
        <AlertTriangle className="h-6 w-6" aria-hidden />
      </span>
      <h1 className="mt-5 font-serif text-[2.6rem] font-semibold leading-none text-ink">{t("Something went wrong")}</h1>
      <p className="mt-3 max-w-sm text-taupe">{t("We couldn’t load this page. Check your connection and try again.")}</p>
      {error.digest && <p className="mt-2 font-mono text-xs text-taupe">{t("Reference: {code}", { code: error.digest })}</p>}
      <button
        onClick={reset}
        className="mt-7 inline-flex h-11 items-center gap-2 rounded-pill bg-accent px-6 text-sm font-semibold text-white transition-colors hover:bg-accent/90"
      >
        <RotateCw className="h-4 w-4" aria-hidden /> {t("Try again")}
      </button>
    </main>
  );
}
