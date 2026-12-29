"use client";

import Link from "next/link";
import { useT } from "@/lib/i18n/client";
import { msg } from "@/lib/i18n/core";

const FOOTER_COLUMNS = [
  {
    heading: msg("Book"),
    links: [
      { href: "/search", label: msg("All salons") },
      { href: "/search?category=womens", label: msg("Women's salons") },
      { href: "/search?category=mens", label: msg("Men's barbers & grooming") },
      { href: "/search?category=unisex", label: msg("Unisex salons") },
      { href: "/account", label: msg("My bookings") },
    ],
  },
  {
    heading: msg("For salons"),
    links: [
      { href: "/join", label: msg("List your salon") },
      { href: "/admin/login", label: msg("Salon owner sign in") },
    ],
  },
];

export default function Footer() {
  const t = useT();
  return (
    <footer className="relative bg-forest text-white">
      <span className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-champagne/50 to-transparent" aria-hidden />
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-14 sm:px-8 sm:py-20 md:grid-cols-[1.6fr_1fr_1fr]">
        <div>
          <Link href="/" className="font-serif text-[1.9rem] font-semibold leading-none">
            Ceylon <span className="italic text-champagne">Bellezza</span>
          </Link>
          <p className="mt-4 max-w-sm text-sm leading-relaxed text-white/65">
            {t("Hair, beauty and grooming salons across Sri Lanka. Compare services and prices, then book your appointment online.")}
          </p>
        </div>
        {FOOTER_COLUMNS.map((column) => (
          <div key={column.heading}>
            <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne">{t(column.heading)}</p>
            <ul className="mt-4 flex flex-col gap-3">
              {column.links.map((link) => (
                <li key={link.label}>
                  <Link href={link.href} className="text-sm text-white/65 transition-colors hover:text-white">
                    {t(link.label)}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <div className="border-t border-white/10">
        <p className="mx-auto max-w-6xl px-5 py-6 text-xs text-white/60 sm:px-8">© {new Date().getFullYear()} Ceylon Bellezza. {t("Prices are set by each salon and paid at the salon.")}</p>
      </div>
    </footer>
  );
}
