import { Clock3, MapPin, Navigation, Phone } from "lucide-react";
import { SalonDetail } from "@/lib/types";
import { formatCurrency } from "@/lib/format";
import { WEEKDAYS } from "@/lib/weekdays";
import { getT } from "@/lib/i18n/server";

function directionsUrl(salon: SalonDetail): string {
  const destination =
    salon.latitude != null && salon.longitude != null
      ? `${salon.latitude},${salon.longitude}`
      : `${salon.address}, ${salon.city}`;
  return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination)}`;
}

export default async function SalonRightRail({ salon }: { salon: SalonDetail }) {
  const t = await getT();
  const prices = salon.services.map((s) => s.price);
  const startingPrice = prices.length > 0 ? Math.min(...prices) : null;
  const durations = salon.services.flatMap((s) => [s, ...s.options].map((way) => way.duration_minutes));

  return (
    <aside className="flex flex-col gap-4 lg:sticky lg:top-36">
      <div className="relative overflow-hidden rounded-xl bg-forest p-6 text-white shadow-md">
        <span className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-champagne/70 to-transparent" aria-hidden />
        <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne">{salon.takes_online_bookings ? t("Book online") : t("Prices")}</p>
        <p className="mt-4 text-sm text-white/70">{t("Services from")}</p>
        <p className="mt-0.5 font-serif text-[2.6rem] font-semibold leading-none">{startingPrice != null ? formatCurrency(startingPrice) : t("On request")}</p>
        {durations.length > 0 && (
          <p className="mt-2 inline-flex items-center gap-1.5 text-xs text-white/60">
            <Clock3 className="h-3.5 w-3.5" aria-hidden /> {t("{shortest}–{longest} min appointments", { shortest: Math.min(...durations), longest: Math.max(...durations) })}
          </p>
        )}
        {salon.takes_online_bookings ? (
          <>
            <a href="#book" className="mt-6 flex h-12 items-center justify-center rounded-pill bg-champagne text-[15px] font-semibold text-forest transition-colors hover:bg-champagne/90">
              {t("Book an appointment")}
            </a>
            <p className="mt-3 text-center text-xs text-white/60">{salon.booking_rules.confirms_automatically ? t("Pay at the salon. Your time is confirmed at once.") : t("Pay at the salon. The salon confirms your time.")}</p>
          </>
        ) : (
          <p className="mt-6 text-sm text-white/70">{t("Contact the salon to make an appointment.")}</p>
        )}
      </div>

      {salon.opening_hours?.length > 0 && (
        <div className="rounded-xl border border-line/80 bg-card p-6 shadow-xs">
          <h2 className="text-2xs font-semibold uppercase tracking-[0.16em] text-taupe">{t("Opening hours")}</h2>
          <dl className="mt-3 space-y-1.5 text-sm">
            {WEEKDAYS.map((day, index) => {
              const hours = salon.opening_hours.find((h) => h.day_of_week === index);
              return (
                <div key={day} className="flex justify-between gap-4">
                  <dt className={hours ? "text-ink" : "text-taupe"}>{t(day)}</dt>
                  <dd className={hours ? "font-mono text-[13px] text-ink" : "text-taupe"}>{hours ? `${hours.start_time} – ${hours.end_time}` : t("Closed")}</dd>
                </div>
              );
            })}
          </dl>
        </div>
      )}

      <div className="rounded-xl border border-line/80 bg-card p-6 shadow-xs">
        <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-taupe">{t("Location")}</p>
        <p className="mt-3 flex items-start gap-2 text-sm text-ink">
          <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-champagne-dark" aria-hidden />
          {salon.address}, {salon.city}
        </p>
        {salon.phone && (
          <a href={`tel:${salon.phone.replace(/[^\d+]/g, "")}`} className="mt-3 flex items-center gap-2 text-sm font-medium text-ink hover:text-accent">
            <Phone className="h-4 w-4 shrink-0 text-champagne-dark" aria-hidden />
            {salon.phone}
          </a>
        )}
        <a
          href={directionsUrl(salon)}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-4 flex h-10 items-center justify-center gap-2 rounded-pill border border-line text-sm font-medium text-ink transition-colors hover:border-accent/40 hover:text-accent"
        >
          <Navigation className="h-4 w-4" aria-hidden /> {t("Get directions")}
        </a>
      </div>
    </aside>
  );
}
