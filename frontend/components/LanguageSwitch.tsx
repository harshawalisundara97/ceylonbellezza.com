"use client";

import { useRouter } from "next/navigation";
import { useLanguage, useT } from "@/lib/i18n/client";
import { LANGUAGE_COOKIE, LANGUAGES } from "@/lib/i18n/core";

const YEAR = 365 * 24 * 60 * 60;

/** Appears once a second language is offered: see lib/i18n/core.ts. */
export default function LanguageSwitch() {
  const t = useT();
  const { lang, offered } = useLanguage();
  const router = useRouter();
  if (offered.length < 2) return null;

  function choose(next: string) {
    document.cookie = `${LANGUAGE_COOKIE}=${next}; path=/; max-age=${YEAR}; samesite=lax`;
    router.refresh();
  }

  return (
    <select
      value={lang}
      onChange={(event) => choose(event.target.value)}
      aria-label={t("Language")}
      className="h-10 rounded-pill border border-line bg-card px-2 text-sm text-ink sm:px-3"
    >
      {offered.map((one) => (
        <option key={one} value={one} lang={one}>{LANGUAGES[one].name}</option>
      ))}
    </select>
  );
}
