"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ChevronDown, MapPin, Search, Sparkles } from "lucide-react";
import { cn } from "@/components/ui/cn";
import { useT } from "@/lib/i18n/client";

interface SearchBarCardProps {
  cities: string[];
  className?: string;
}

const selectClass =
  "h-11 w-full cursor-pointer appearance-none bg-transparent pr-6 text-[15px] text-ink focus:outline-none";

export default function SearchBarCard({ cities, className }: SearchBarCardProps) {
  const t = useT();
  const router = useRouter();
  const [service, setService] = useState("");
  const [location, setLocation] = useState("");
  const [category, setCategory] = useState("");

  function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const params = new URLSearchParams();
    if (service.trim()) params.set("service", service.trim());
    if (location) params.set("location", location);
    if (category) params.set("category", category);
    router.push(`/search${params.toString() ? `?${params.toString()}` : ""}`);
  }

  return (
    <form
      onSubmit={handleSubmit}
      role="search"
      className={cn(
        "grid gap-1 rounded-xl border border-line/70 bg-card p-2 shadow-floating md:grid-cols-[1.4fr_1fr_1fr_auto] md:items-center md:gap-0",
        className
      )}
    >
      <label className="group flex items-center gap-3 rounded-lg px-4 py-2 transition-colors focus-within:bg-surface/70 hover:bg-surface/50">
        <Search className="h-[18px] w-[18px] shrink-0 text-champagne-dark" aria-hidden />
        <span className="min-w-0 flex-1">
          <span className="block text-2xs font-semibold uppercase tracking-[0.14em] text-taupe">{t("Service or salon")}</span>
          <input
            type="text"
            maxLength={100}
            value={service}
            onChange={(event) => setService(event.target.value)}
            placeholder={t("Haircut, facial, a salon's name")}
            className="h-7 w-full bg-transparent text-[15px] text-ink placeholder:text-taupe focus:outline-none"
          />
        </span>
      </label>
      <label className="relative flex items-center gap-3 rounded-lg px-4 py-2 transition-colors focus-within:bg-surface/70 hover:bg-surface/50 md:border-l md:border-hairline">
        <MapPin className="h-[18px] w-[18px] shrink-0 text-champagne-dark" aria-hidden />
        <span className="min-w-0 flex-1">
          <span className="block text-2xs font-semibold uppercase tracking-[0.14em] text-taupe">{t("City")}</span>
          <select value={location} onChange={(e) => setLocation(e.target.value)} className={cn(selectClass, "h-7")} aria-label={t("City")}>
            <option value="">{t("Anywhere in Sri Lanka")}</option>
            {cities.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </span>
        <ChevronDown className="pointer-events-none absolute right-4 h-4 w-4 text-taupe" aria-hidden />
      </label>
      <label className="relative flex items-center gap-3 rounded-lg px-4 py-2 transition-colors focus-within:bg-surface/70 hover:bg-surface/50 md:border-l md:border-hairline">
        <Sparkles className="h-[18px] w-[18px] shrink-0 text-champagne-dark" aria-hidden />
        <span className="min-w-0 flex-1">
          <span className="block text-2xs font-semibold uppercase tracking-[0.14em] text-taupe">{t("For")}</span>
          <select value={category} onChange={(e) => setCategory(e.target.value)} className={cn(selectClass, "h-7")} aria-label={t("Salon type")}>
            <option value="">{t("Everyone")}</option>
            <option value="womens">{t("Women")}</option>
            <option value="mens">{t("Men")}</option>
            <option value="unisex">{t("Unisex salons")}</option>
          </select>
        </span>
        <ChevronDown className="pointer-events-none absolute right-4 h-4 w-4 text-taupe" aria-hidden />
      </label>
      <button
        type="submit"
        className="mt-1 inline-flex h-14 items-center justify-center gap-2 rounded-lg bg-accent px-7 text-[15px] font-semibold text-white transition-colors hover:bg-accent/90 md:ml-2 md:mt-0"
      >
        <Search className="h-4 w-4" aria-hidden /> {t("Find salons")}
      </button>
    </form>
  );
}
