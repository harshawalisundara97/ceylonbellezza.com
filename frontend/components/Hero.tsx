"use client";

import { motion } from "framer-motion";
import SmartImage from "@/components/ui/SmartImage";
import { STOCK } from "@/lib/images";
import SearchBarCard from "./SearchBarCard";
import { useT } from "@/lib/i18n/client";

interface HeroProps {
  salonCount: number;
  cities: string[];
  lowestPrice: number | null;
}

const ease = [0.22, 1, 0.36, 1] as const;

export default function Hero({ salonCount, cities, lowestPrice }: HeroProps) {
  const t = useT();
  return (
    <section className="relative overflow-hidden">
      <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 pb-10 pt-8 sm:px-8 lg:grid-cols-[1.05fr_1fr] lg:gap-14 lg:pb-16 lg:pt-14">
        <motion.div initial={{ opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.6, ease }}>
          <p className="flex items-center gap-3 text-2xs font-semibold uppercase tracking-[0.2em] text-champagne-dark">
            <span className="h-px w-8 bg-champagne" aria-hidden />
            {t("Salons across Sri Lanka")}
          </p>
          <h1 className="mt-5 font-serif text-[2.9rem] font-semibold leading-[0.98] tracking-tight text-ink sm:text-[4.1rem]">
            {t.rich("The chair is {break}{waiting}", { break: <br />, waiting: <span className="italic text-accent">{t("waiting for you.")}</span> })}
          </h1>
          <p className="mt-5 max-w-md text-[17px] leading-relaxed text-taupe">
            {t("Compare hair, beauty and grooming salons near you, see real prices and the people who’ll look after you, then book in a minute.")}
          </p>
          {salonCount > 0 && (
            <dl className="mt-8 flex flex-wrap gap-x-10 gap-y-4">
              <div>
                <dt className="text-xs text-taupe">{t("Salons to book")}</dt>
                <dd className="font-serif text-4xl font-semibold text-ink">{salonCount}</dd>
              </div>
              <div>
                <dt className="text-xs text-taupe">{t("Cities")}</dt>
                <dd className="font-serif text-4xl font-semibold text-ink">{cities.length}</dd>
              </div>
              {lowestPrice != null && (
                <div>
                  <dt className="text-xs text-taupe">{t("Services from")}</dt>
                  <dd className="font-serif text-4xl font-semibold text-ink">Rs.&nbsp;{Math.round(lowestPrice).toLocaleString("en-US")}</dd>
                </div>
              )}
            </dl>
          )}
        </motion.div>

        <motion.div
          className="relative"
          initial={{ opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          transition={{ duration: 0.8, ease, delay: 0.1 }}
        >
          <div className="relative">
            <SmartImage src={STOCK.hero.src} alt={t(STOCK.hero.alt)} eager className="aspect-[4/5] w-full rounded-[2rem] rounded-tl-[7rem] sm:aspect-[5/5]" />
            <div className="pointer-events-none absolute inset-0 rounded-[2rem] rounded-tl-[7rem] ring-1 ring-inset ring-ink/5" aria-hidden />
          </div>
          <div className="absolute -bottom-5 -left-3 hidden rounded-lg border border-line/70 bg-card/95 px-5 py-4 shadow-floating backdrop-blur sm:block lg:-left-10">
            <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-champagne-dark">{t("How it works")}</p>
            <p className="mt-1 max-w-[220px] text-sm leading-snug text-ink">{t("Pick a service and stylist, choose a time, and the salon confirms your booking.")}</p>
          </div>
        </motion.div>
      </div>

      <motion.div
        className="mx-auto max-w-6xl px-5 pb-6 sm:px-8"
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.6, ease, delay: 0.25 }}
      >
        <SearchBarCard cities={cities} />
      </motion.div>
    </section>
  );
}
