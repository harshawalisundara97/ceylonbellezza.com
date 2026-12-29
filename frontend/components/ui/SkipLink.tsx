"use client";

import { useT } from "@/lib/i18n/client";

/** The first stop for the Tab key: jumps past the menu to the element with id "content". */
export default function SkipLink() {
  const t = useT();
  return (
    <a
      href="#content"
      className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[80] focus:rounded-sm focus:bg-card focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-ink focus:shadow-md"
    >
      {t("Skip to content")}
    </a>
  );
}
