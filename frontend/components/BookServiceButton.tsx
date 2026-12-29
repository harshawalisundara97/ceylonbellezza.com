"use client";

import { useT } from "@/lib/i18n/client";

export const SELECT_SERVICE_EVENT = "cb:select-service";

/** Pre-selects a service in the booking form on the same page and scrolls to it. */
export default function BookServiceButton({ serviceId, serviceName }: { serviceId: string; serviceName: string }) {
  const t = useT();
  return (
    <button
      type="button"
      onClick={() => {
        window.dispatchEvent(new CustomEvent(SELECT_SERVICE_EVENT, { detail: serviceId }));
        document.getElementById("book")?.scrollIntoView({ behavior: "smooth", block: "start" });
      }}
      className="rounded-pill border border-line bg-card px-4 py-1.5 text-[13px] font-medium text-ink transition-colors hover:border-accent hover:bg-accent hover:text-white"
      aria-label={t("Book {service}", { service: serviceName })}
    >
      {t("Book")}
    </button>
  );
}
