"use client";

import Input from "@/components/ui/Input";
import { formatCurrency } from "@/lib/format";
import { cn } from "@/components/ui/cn";
import { useT } from "@/lib/i18n/client";
import { msg } from "@/lib/i18n/core";

const CATEGORIES = [
  { value: "womens", label: msg("Women's") },
  { value: "mens", label: msg("Men's") },
  { value: "unisex", label: msg("Unisex") },
];

interface SearchFiltersProps {
  /** Lowest and highest starting price of all salons. */
  priceBounds: { min: number; max: number };
  priceRange: { min: number; max: number };
  onPriceRangeChange: (range: { min: number; max: number }) => void;
  category: string;
  onCategoryChange: (category: string) => void;
  cities: { name: string; count: number }[];
  city: string;
  onCityChange: (city: string) => void;
  day: string;
  firstDay: string;
  lastDay: string;
  onDayChange: (day: string) => void;
  onClearAll: () => void;
  hasActiveFilters: boolean;
}

const chip = (active: boolean) =>
  cn(
    "rounded-pill border px-3.5 py-1.5 text-sm transition-colors",
    active ? "border-accent bg-accent text-white" : "border-line bg-card text-ink hover:border-accent/40"
  );

export default function SearchFilters({
  priceBounds,
  priceRange,
  onPriceRangeChange,
  category,
  onCategoryChange,
  cities,
  city,
  onCityChange,
  day,
  firstDay,
  lastDay,
  onDayChange,
  onClearAll,
  hasActiveFilters,
}: SearchFiltersProps) {
  const t = useT();
  const span = Math.max(1, priceBounds.max - priceBounds.min);
  return (
    <div className="rounded-lg border border-line/80 bg-card p-5 shadow-xs lg:sticky lg:top-24">
      <div className="flex items-center justify-between">
        <h2 className="font-serif text-xl font-semibold text-ink">{t("Refine")}</h2>
        {hasActiveFilters && (
          <button type="button" onClick={onClearAll} className="text-sm font-medium text-accent hover:underline">
            {t("Clear all")}
          </button>
        )}
      </div>

      <div className="mt-5 border-t border-hairline pt-5">
        <label htmlFor="free-on" className="text-2xs font-semibold uppercase tracking-[0.14em] text-taupe">{t("Free on")}</label>
        <Input id="free-on" type="date" className="mt-3" min={firstDay} max={lastDay} value={day} onChange={(e) => onDayChange(e.target.value)} />
      </div>

      <fieldset className="mt-5 border-t border-hairline pt-5">
        <legend className="text-2xs font-semibold uppercase tracking-[0.14em] text-taupe">{t("Salon for")}</legend>
        <div className="mt-3 flex flex-wrap gap-2">
          {CATEGORIES.map((option) => (
            <button
              key={option.value}
              type="button"
              aria-pressed={category === option.value}
              onClick={() => onCategoryChange(category === option.value ? "" : option.value)}
              className={chip(category === option.value)}
            >
              {t(option.label)}
            </button>
          ))}
        </div>
      </fieldset>

      {cities.length > 0 && (
        <fieldset className="mt-5 border-t border-hairline pt-5">
          <legend className="text-2xs font-semibold uppercase tracking-[0.14em] text-taupe">{t("City")}</legend>
          <div className="mt-3 flex flex-wrap gap-2">
            {cities.map((c) => (
              <button key={c.name} type="button" aria-pressed={city.toLowerCase() === c.name.toLowerCase()} onClick={() => onCityChange(city.toLowerCase() === c.name.toLowerCase() ? "" : c.name)} className={chip(city.toLowerCase() === c.name.toLowerCase())}>
                {c.name} <span className="ml-0.5 font-mono text-xs">{c.count}</span>
              </button>
            ))}
          </div>
        </fieldset>
      )}

      {priceBounds.max > priceBounds.min && (
        <fieldset className="mt-5 border-t border-hairline pt-5">
          <legend className="text-2xs font-semibold uppercase tracking-[0.14em] text-taupe">{t("Starting price")}</legend>
          <div className="mt-3 flex items-center justify-between font-mono text-[13px] text-ink">
            <span>{formatCurrency(priceRange.min)}</span>
            <span>{formatCurrency(priceRange.max)}</span>
          </div>
          <div className="relative mt-3 h-1.5 rounded-pill bg-surface" aria-hidden>
            <div
              className="absolute inset-y-0 rounded-pill bg-accent"
              style={{ left: `${((priceRange.min - priceBounds.min) / span) * 100}%`, right: `${100 - ((priceRange.max - priceBounds.min) / span) * 100}%` }}
            />
          </div>
          <div className="mt-3 flex flex-col gap-2">
            <label className="flex items-center gap-3 text-xs text-taupe">
              <span className="w-8">{t("Min")}</span>
              <input
                type="range"
                min={priceBounds.min}
                max={priceBounds.max}
                value={priceRange.min}
                onChange={(event) => onPriceRangeChange({ min: Math.min(Number(event.target.value), priceRange.max), max: priceRange.max })}
                aria-label={t("Minimum starting price")}
                className="w-full accent-accent"
              />
            </label>
            <label className="flex items-center gap-3 text-xs text-taupe">
              <span className="w-8">{t("Max")}</span>
              <input
                type="range"
                min={priceBounds.min}
                max={priceBounds.max}
                value={priceRange.max}
                onChange={(event) => onPriceRangeChange({ min: priceRange.min, max: Math.max(Number(event.target.value), priceRange.min) })}
                aria-label={t("Maximum starting price")}
                className="w-full accent-accent"
              />
            </label>
          </div>
        </fieldset>
      )}
    </div>
  );
}
