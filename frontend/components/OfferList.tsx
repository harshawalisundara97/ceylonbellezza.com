import { formatCurrency } from "@/lib/format";
import { getT } from "@/lib/i18n/server";
import { fromIsoDate } from "@/lib/salonTime";
import type { SalonDetail } from "@/lib/types";

export default async function OfferList({ promotions, packages }: Pick<SalonDetail, "promotions" | "packages">) {
  const t = await getT();
  return (
    <section aria-labelledby="offers" className="pt-10">
      <h2 id="offers" className="font-serif text-[2.2rem] font-semibold leading-none text-ink">{t("Offers")}</h2>
      <p className="mt-3 text-sm text-taupe">{t("Ask for them at the salon when you pay.")}</p>
      <ul className="mt-5 grid gap-3 sm:grid-cols-2">
        {promotions.map((p, i) => (
          <li key={`promotion-${i}`} className="rounded-lg border border-line/80 bg-card p-5 shadow-xs">
            <p className="break-words font-medium text-ink">{p.name}</p>
            <p className="mt-1 font-serif text-2xl font-semibold text-ink">
              {p.percent !== null ? t("{percent}% off", { percent: p.percent }) : t("{amount} off", { amount: formatCurrency(p.amount ?? 0) })}
            </p>
            <p className="mt-1 text-sm text-taupe">{p.service_name ?? t("Every service")}</p>
            <p className="text-sm text-taupe">
              {t("For visits until {day}", { day: t.date(fromIsoDate(p.last_day), { day: "numeric", month: "long" }) })}
              {p.once_per_client && <span className="block">{t("Once for each client")}</span>}
            </p>
          </li>
        ))}
        {packages.map((p, i) => (
          <li key={`package-${i}`} className="rounded-lg border border-line/80 bg-card p-5 shadow-xs">
            <p className="break-words font-medium text-ink">{p.name}</p>
            <p className="mt-1 font-serif text-2xl font-semibold text-ink">{formatCurrency(p.price)}</p>
            <p className="mt-1 text-sm text-taupe">{t("{count} visits", { count: p.visits })}, {p.service_name}</p>
            <p className="text-sm text-taupe">{t("To use within {count} days", { count: p.valid_days })}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}
