"use client";

import { useEffect, useMemo, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { SearchX } from "lucide-react";
import { getSalons } from "@/lib/api";
import { SalonSummary } from "@/lib/types";
import { categoryLabel } from "@/lib/salonMeta";
import SearchResultCard from "./SearchResultCard";
import SearchFilters from "./SearchFilters";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import SearchInput from "@/components/ui/SearchInput";
import Dropdown from "@/components/ui/Dropdown";

type Sort = "name" | "price-asc" | "price-desc";

export default function SearchResults() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const service = searchParams.get("service") ?? "";
  const location = searchParams.get("location") ?? "";
  const categoryParam = searchParams.get("category");

  const [salons, setSalons] = useState<SalonSummary[] | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [query, setQuery] = useState(service);
  const [category, setCategory] = useState<string | null>(categoryParam);
  const [city, setCity] = useState(location);
  const [priceRange, setPriceRange] = useState<{ min: number; max: number } | null>(null);
  const [sort, setSort] = useState<Sort>("name");

  // Keep local state in step with the URL (e.g. header links to a category).
  useEffect(() => {
    setQuery(service);
    setCategory(categoryParam);
    setCity(location);
  }, [service, categoryParam, location]);

  function loadSalons() {
    setLoadError(false);
    setSalons(null);
    getSalons()
      .then(setSalons)
      .catch(() => {
        setLoadError(true);
        setSalons([]);
      });
  }

  useEffect(loadSalons, []);

  function syncUrl(next: { service?: string; location?: string; category?: string | null }) {
    const params = new URLSearchParams(searchParams.toString());
    for (const [key, value] of Object.entries(next)) {
      if (value) params.set(key, value);
      else params.delete(key);
    }
    router.replace(`${pathname}${params.toString() ? `?${params.toString()}` : ""}`, { scroll: false });
  }

  const priceBounds = useMemo(() => {
    const prices = (salons ?? []).map((s) => s.starting_price).filter((p): p is number => p != null);
    if (prices.length === 0) return { min: 0, max: 0 };
    return { min: Math.min(...prices), max: Math.max(...prices) };
  }, [salons]);

  const cities = useMemo(() => {
    const counts = new Map<string, number>();
    for (const s of salons ?? []) counts.set(s.city, (counts.get(s.city) ?? 0) + 1);
    return Array.from(counts.entries())
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => a.name.localeCompare(b.name));
  }, [salons]);

  const effectivePriceRange = priceRange ?? priceBounds;

  const filtered = useMemo(() => {
    if (!salons) return [];
    const q = query.trim().toLowerCase();
    const loc = city.trim().toLowerCase();
    const list = salons.filter((salon) => {
      if (q && !salon.name.toLowerCase().includes(q)) return false;
      if (loc && !salon.city.toLowerCase().includes(loc)) return false;
      if (category && salon.category !== category) return false;
      if (priceRange) {
        if (salon.starting_price == null) return false;
        if (salon.starting_price < priceRange.min || salon.starting_price > priceRange.max) return false;
      }
      return true;
    });
    const price = (s: SalonSummary) => s.starting_price ?? Number.POSITIVE_INFINITY;
    if (sort === "price-asc") return [...list].sort((a, b) => price(a) - price(b));
    if (sort === "price-desc") return [...list].sort((a, b) => (b.starting_price ?? -1) - (a.starting_price ?? -1));
    return [...list].sort((a, b) => a.name.localeCompare(b.name));
  }, [salons, query, city, category, priceRange, sort]);

  const hasActiveFilters = Boolean(category || city || priceRange || query);

  function handleClearAll() {
    setCategory(null);
    setPriceRange(null);
    setCity("");
    setQuery("");
    router.replace(pathname, { scroll: false });
  }

  const titleParts = [category ? `${categoryLabel(category)} salons` : "Salons", city ? `in ${city}` : "across Sri Lanka"];

  return (
    <div className="mx-auto max-w-6xl px-5 pb-20 pt-8 sm:px-8 sm:pt-12">
      <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne">Find a salon</p>
      <h1 className="mt-2 font-serif text-[2.5rem] font-semibold leading-tight text-ink sm:text-[3rem]">{titleParts.join(" ")}</h1>

      <div className="mt-8 grid grid-cols-1 items-start gap-8 lg:grid-cols-[290px_1fr]">
        <SearchFilters
          priceBounds={priceBounds}
          priceRange={effectivePriceRange}
          onPriceRangeChange={setPriceRange}
          category={category}
          onCategoryChange={(c) => {
            setCategory(c);
            syncUrl({ category: c });
          }}
          cities={cities}
          city={city}
          onCityChange={(c) => {
            setCity(c);
            syncUrl({ location: c });
          }}
          onClearAll={handleClearAll}
          hasActiveFilters={hasActiveFilters}
        />

        <div>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <SearchInput
              label="Search salons by name"
              placeholder="Search by salon name"
              value={query}
              onChange={(v) => {
                setQuery(v);
                syncUrl({ service: v });
              }}
              className="flex-1"
            />
            <label className="flex items-center gap-2 text-sm text-taupe">
              <span className="whitespace-nowrap">Sort by</span>
              <Dropdown value={sort} onChange={(e) => setSort(e.target.value as Sort)} className="w-44">
                <option value="name">Name</option>
                <option value="price-asc">Lowest price</option>
                <option value="price-desc">Highest price</option>
              </Dropdown>
            </label>
          </div>

          {salons === null ? (
            <div className="mt-6 space-y-5">
              <Skeleton className="h-[190px] w-full rounded-lg" />
              <Skeleton className="h-[190px] w-full rounded-lg" />
              <Skeleton className="h-[190px] w-full rounded-lg" />
            </div>
          ) : loadError ? (
            <div className="mt-6"><ErrorState message="We couldn't load salons right now. Check your connection and try again." onRetry={loadSalons} /></div>
          ) : (
            <>
              <p className="mt-5 text-sm text-taupe" aria-live="polite">
                {filtered.length} {filtered.length === 1 ? "salon" : "salons"} found
              </p>
              {filtered.length === 0 ? (
                <EmptyState
                  className="mt-4"
                  icon={SearchX}
                  title="No salons match your search"
                  description="Try another city or salon type, or widen the price range."
                  action={hasActiveFilters ? <button type="button" onClick={handleClearAll} className="text-sm font-medium text-accent hover:underline">Clear all filters</button> : undefined}
                />
              ) : (
                <div className="mt-4 flex flex-col gap-5">
                  {filtered.map((salon) => (
                    <SearchResultCard key={salon.id} salon={salon} />
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
