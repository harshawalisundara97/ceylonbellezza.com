"use client";

import Link from "next/link";
import { motion } from "framer-motion";
import { ArrowRight } from "lucide-react";
import { SalonSummary } from "@/lib/types";
import { staggerContainer } from "@/lib/motion";
import EmptyState from "@/components/ui/EmptyState";
import SalonCard from "./SalonCard";
import { useT } from "@/lib/i18n/client";

export default function SalonDirectory({ salons, total }: { salons: SalonSummary[]; total: number }) {
  const t = useT();
  return (
    <section className="mx-auto max-w-6xl px-5 py-14 sm:px-8 sm:py-20" aria-labelledby="salons-heading">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne-dark">{t("Book today")}</p>
          <h2 id="salons-heading" className="mt-2 font-serif text-[2.5rem] font-semibold leading-none text-ink">{t("Salons on Ceylon Bellezza")}</h2>
        </div>
        {total > salons.length && (
          <Link href="/search" className="inline-flex items-center gap-1.5 text-sm font-medium text-accent hover:underline">
            {t("See all {count} salons", { count: total })} <ArrowRight className="h-4 w-4" aria-hidden />
          </Link>
        )}
      </div>

      {salons.length === 0 ? (
        <EmptyState className="mt-8" title={t("No salons listed yet")} description={t("Salons are joining soon. Own a salon? List it with us.")} action={<Link href="/join" className="text-sm font-medium text-accent hover:underline">{t("List your salon")}</Link>} />
      ) : (
        <motion.div
          initial="hidden"
          whileInView="visible"
          viewport={{ once: true, margin: "-60px" }}
          variants={staggerContainer}
          className="mt-8 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4"
        >
          {salons.map((salon) => (
            <SalonCard key={salon.id} salon={salon} />
          ))}
        </motion.div>
      )}
    </section>
  );
}
