"use client";

import Link from "next/link";
import { ArrowRight, MapPin } from "lucide-react";
import { SearchedSalon } from "@/lib/types";
import { formatCurrency } from "@/lib/format";
import { categoryLabel, salonCover } from "@/lib/salonMeta";
import Stars from "@/components/ui/Stars";
import SmartImage from "@/components/ui/SmartImage";
import { useT } from "@/lib/i18n/client";

export default function SearchResultCard({ salon }: { salon: SearchedSalon }) {
  const t = useT();
  return (
    <article className="group">
      <Link
        href={`/salons/${salon.slug}`}
        className="flex flex-col overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs transition-[box-shadow,border-color] duration-300 hover:border-line hover:shadow-md sm:flex-row"
      >
        <SmartImage
          src={salonCover(salon)}
          alt={`${salon.name}, ${salon.city}`}
          fallbackLabel={salon.name}
          className="aspect-[16/10] w-full shrink-0 sm:aspect-auto sm:h-auto sm:min-h-[190px] sm:w-[260px]"
          imgClassName="transition-transform duration-700 group-hover:scale-[1.04]"
        />
        <div className="flex flex-1 flex-col p-5">
          <span className="w-fit rounded-pill bg-accent-light px-2.5 py-0.5 text-xs font-medium text-accent">{t(categoryLabel(salon.category))}</span>
          <h3 className="mt-2.5 font-serif text-[1.75rem] font-semibold leading-tight text-ink group-hover:text-accent">{salon.name}</h3>
          <p className="mt-1 flex items-center gap-1 text-sm text-taupe">
            <MapPin className="h-3.5 w-3.5" aria-hidden /> {salon.city}
            {salon.distance_km !== null && ` · ${t("about {count} km away", { count: Math.max(1, Math.round(salon.distance_km)) })}`}
          </p>
          {salon.rating !== null && (
            <p className="mt-1.5 flex items-center gap-1.5 text-sm text-taupe">
              <Stars rating={salon.rating} /> {salon.rating.toFixed(1)} ({salon.review_count})
            </p>
          )}
          {salon.matching_services.length > 0 && (
            <ul className="mt-3 space-y-0.5 text-sm text-ink">
              {salon.matching_services.map((service, i) => (
                <li key={i}>{service.name} <span className="text-taupe">{service.has_options ? t("From {price}", { price: formatCurrency(service.price) }) : formatCurrency(service.price)}</span></li>
              ))}
            </ul>
          )}
          <div className="min-h-4 flex-1" aria-hidden />
          <div className="flex items-center justify-between gap-4 border-t border-hairline pt-4">
            <p className="text-sm text-taupe">
              {salon.starting_price != null ? (
                t.rich("Services from {price}", { price: <span className="font-semibold text-ink">{formatCurrency(salon.starting_price)}</span> })
              ) : (
                t("Prices on request")
              )}
            </p>
            <span className="inline-flex items-center gap-1.5 rounded-pill bg-accent px-5 py-2.5 text-sm font-semibold text-white transition-colors group-hover:bg-accent/90">
              {t("View & book")} <ArrowRight className="h-4 w-4" aria-hidden />
            </span>
          </div>
        </div>
      </Link>
    </article>
  );
}
