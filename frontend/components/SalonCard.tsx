"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { ArrowUpRight, MapPin } from "lucide-react";
import { SalonSummary } from "@/lib/types";
import { formatCurrency } from "@/lib/format";
import { staggerItem } from "@/lib/motion";
import { categoryLabel, salonCover } from "@/lib/salonMeta";
import SmartImage from "@/components/ui/SmartImage";
import { useT } from "@/lib/i18n/client";

export default function SalonCard({ salon }: { salon: SalonSummary }) {
  const t = useT();
  return (
    <motion.article variants={staggerItem} className="group h-full">
      <Link
        href={`/salons/${salon.slug}`}
        className="flex h-full flex-col overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs transition-[box-shadow,transform,border-color] duration-300 hover:-translate-y-1 hover:border-line hover:shadow-md"
      >
        <div className="relative">
          <SmartImage
            src={salonCover(salon)}
            alt={`${salon.name}, ${salon.city}`}
            fallbackLabel={salon.name}
            className="aspect-[4/3] w-full"
            imgClassName="transition-transform duration-700 ease-out group-hover:scale-[1.04]"
          />
          <span className="absolute left-3 top-3 rounded-pill bg-card/95 px-2.5 py-1 text-xs font-medium text-ink shadow-xs backdrop-blur">
            {t(categoryLabel(salon.category))}
          </span>
        </div>
        <div className="flex flex-1 flex-col p-4">
          <h3 className="font-serif text-[1.45rem] font-semibold leading-tight text-ink">{salon.name}</h3>
          <p className="mt-1 flex items-center gap-1 text-sm text-taupe">
            <MapPin className="h-3.5 w-3.5" aria-hidden />
            {salon.city}
          </p>
          <div className="min-h-4 flex-1" aria-hidden />
          <div className="flex items-end justify-between border-t border-hairline pt-3">
            <p className="text-sm text-taupe">
              {salon.starting_price != null ? (
                t.rich("From {price}", { price: <span className="font-semibold text-ink">{formatCurrency(salon.starting_price)}</span> })
              ) : (
                t("Prices on request")
              )}
            </p>
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-surface text-accent transition-colors group-hover:bg-accent group-hover:text-champagne" aria-hidden>
              <ArrowUpRight className="h-4 w-4" />
            </span>
          </div>
        </div>
      </Link>
    </motion.article>
  );
}
