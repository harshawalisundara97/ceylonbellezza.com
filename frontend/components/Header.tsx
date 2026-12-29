"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Menu, X } from "lucide-react";
import LanguageSwitch from "@/components/LanguageSwitch";
import { cn } from "@/components/ui/cn";
import { useT } from "@/lib/i18n/client";
import { msg } from "@/lib/i18n/core";

const NAV_LINKS = [
  { href: "/search", label: msg("Find a salon") },
  { href: "/search?category=womens", label: msg("Women's") },
  { href: "/search?category=mens", label: msg("Men's") },
  { href: "/account", label: msg("My bookings") },
  { href: "/join", label: msg("For business") },
];

export function Wordmark({ className, tone = "ink" }: { className?: string; tone?: "ink" | "light" }) {
  return (
    <Link href="/" className={cn("shrink-0 whitespace-nowrap font-serif text-[1.65rem] font-semibold leading-none tracking-tight", tone === "ink" ? "text-ink" : "text-white", className)}>
      Ceylon <span className={cn("italic", tone === "ink" ? "text-accent" : "text-champagne")}>Bellezza</span>
    </Link>
  );
}

export default function Header() {
  const t = useT();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => setOpen(false), [pathname]);
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  return (
    <header
      className={cn(
        "sticky top-0 z-40 border-b transition-[background-color,border-color,box-shadow] duration-200",
        scrolled || open ? "border-line/70 bg-bg/90 shadow-xs backdrop-blur-md" : "border-transparent bg-bg"
      )}
    >
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-6 px-5 sm:h-[72px] sm:px-8">
        <Wordmark />
        <nav className="hidden items-center gap-1 md:flex" aria-label={t("Main")}>
          {NAV_LINKS.map((link) => {
            const active = !link.href.startsWith("/search") && pathname === link.href;
            return (
              <Link
                key={link.label}
                href={link.href}
                className={cn(
                  "rounded-pill px-3.5 py-2 text-[15px] transition-colors",
                  active ? "text-ink" : "text-taupe hover:bg-ink/[0.04] hover:text-ink"
                )}
              >
                {t(link.label)}
              </Link>
            );
          })}
        </nav>
        <div className="flex items-center gap-2">
          <LanguageSwitch />
          <Link
            href="/admin/login"
            className="hidden h-10 items-center rounded-pill border border-line bg-card px-4 text-sm font-medium text-ink shadow-xs transition-colors hover:border-accent/40 sm:inline-flex"
          >
            {t("Salon sign in")}
          </Link>
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            className="-mr-2 rounded-sm p-2 text-ink hover:bg-ink/5 md:hidden"
            aria-label={open ? t("Close menu") : t("Open menu")}
            aria-expanded={open}
          >
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>
      {open && (
        <nav className="border-t border-line/70 bg-bg px-5 pb-5 pt-2 md:hidden" aria-label={t("Mobile")}>
          <ul className="divide-y divide-hairline">
            {NAV_LINKS.map((link) => (
              <li key={link.label}>
                <Link href={link.href} className="block py-3 text-[15px] font-medium text-ink">
                  {t(link.label)}
                </Link>
              </li>
            ))}
            <li>
              <Link href="/admin/login" className="block py-3 text-[15px] font-medium text-accent">
                {t("Salon sign in")}
              </Link>
            </li>
          </ul>
        </nav>
      )}
    </header>
  );
}
