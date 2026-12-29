"use client";

import { useEffect, useRef, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { LocateFixed, SearchX } from "lucide-react";
import { searchSalons } from "@/lib/api";
import { SalonSearch } from "@/lib/types";
import { SALONS_LABEL } from "@/lib/salonMeta";
import { addDays, formatDate, fromIsoDate, toIsoDate } from "@/lib/salonTime";
import SearchResultCard from "./SearchResultCard";
import SearchFilters from "./SearchFilters";
import Button from "@/components/ui/Button";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import SearchInput from "@/components/ui/SearchInput";
import Dropdown from "@/components/ui/Dropdown";
import { useT } from "@/lib/i18n/client";

const TYPING_PAUSE_MS = 350;
/** Same as BOOKING_HORIZON_DAYS in backend/app/booking_rules.py. */
const DAYS_AHEAD = 90;
const FILTERS = ["service", "location", "category", "day", "min", "max"] as const;
const SORTS = ["name", "rating", "price-asc", "price-desc"];

type Param = (typeof FILTERS)[number] | "sort" | "page";

/**
 * The address holds the search, so it can be shared and the back button works.
 * The visitor's own location is the exception: it stays out of the address.
 */
export default function SearchResults() {
  const t = useT();
  const searchParams = useSearchParams();
  const router = useRouter();
  const pathname = usePathname();
  const get = (name: Param) => searchParams.get(name) ?? "";
  const address = searchParams.toString();
  const city = get("location");
  const category = ["mens", "womens", "unisex"].includes(get("category")) ? get("category") : "";
  const day = /^\d{4}-\d{2}-\d{2}$/.test(get("day")) ? get("day") : "";
  const page = Math.max(1, Math.floor(Number(get("page"))) || 1);

  const [result, setResult] = useState<SalonSearch | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [attempt, setAttempt] = useState(0);
  const [here, setHere] = useState<{ latitude: number; longitude: number } | null>(null);
  const [locating, setLocating] = useState(false);
  const [locationProblem, setLocationProblem] = useState<string | null>(null);
  // What is being typed or dragged. It reaches the address after a short pause.
  const [draft, setDraft] = useState<Partial<Record<Param, string>>>({});
  const timer = useRef<number | undefined>(undefined);
  const heading = useRef<HTMLParagraphElement>(null);

  const sort = here ? "distance" : SORTS.includes(get("sort")) ? get("sort") : "name";

  useEffect(() => {
    let stale = false;
    setLoading(true);
    setError(null);
    const price = (name: Param) => (Number(get(name)) > 0 ? get(name) : undefined);
    searchSalons({
      q: get("service").slice(0, 100), city, category, free_on: day, min_price: price("min"), max_price: price("max"), sort, page, ...here,
    })
      .then((found) => !stale && setResult(found))
      .catch((err: Error) => !stale && setError(err.message))
      .finally(() => !stale && setLoading(false));
    return () => {
      stale = true; // an older, slower answer must not replace a newer one
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [address, here, attempt]);

  // The address is what counts, e.g. after a header link or the back button.
  useEffect(() => {
    window.clearTimeout(timer.current);
    setDraft({});
  }, [address]);
  useEffect(() => () => window.clearTimeout(timer.current), []);

  function change(next: Partial<Record<Param, string>>) {
    window.clearTimeout(timer.current);
    const params = new URLSearchParams(address);
    // Another search starts at its first page.
    for (const [key, value] of Object.entries({ page: "", ...draft, ...next })) {
      if (value) params.set(key, value);
      else params.delete(key);
    }
    if (params.toString() !== address) router.replace(`${pathname}${params.size ? `?${params}` : ""}`, { scroll: false });
  }

  function changeSoon(next: Partial<Record<Param, string>>) {
    setDraft({ ...draft, ...next });
    window.clearTimeout(timer.current);
    timer.current = window.setTimeout(() => change(next), TYPING_PAUSE_MS);
  }

  function clearAll() {
    setDraft({});
    change(Object.fromEntries(FILTERS.map((name) => [name, ""])));
  }

  function nearMe() {
    setLocationProblem(null);
    if (!navigator.geolocation) return setLocationProblem(t("Your browser can't share a location."));
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        setLocating(false);
        change({ sort: "" });
        // About a kilometre: enough to sort by, without saying exactly where someone is.
        setHere({ latitude: Number(coords.latitude.toFixed(2)), longitude: Number(coords.longitude.toFixed(2)) });
      },
      () => {
        setLocating(false);
        setLocationProblem(t("We couldn't get your location. Allow it in your browser, or choose a city instead."));
      },
      { timeout: 10_000, maximumAge: 600_000 }
    );
  }

  const typed = draft.service ?? get("service");
  const bounds = { min: Math.floor(result?.lowest_price ?? 0), max: Math.ceil(result?.highest_price ?? 0) };
  const clamp = (value: string, fallback: number) => Math.min(bounds.max, Math.max(bounds.min, Number(value) || fallback));
  const hasActiveFilters = FILTERS.some((name) => get(name)) || Boolean(typed);
  const today = new Date();
  const place = { salons: t(SALONS_LABEL[category] ?? "Salons"), city };
  const free = { ...place, day: day && t.date(fromIsoDate(day), { weekday: "long", day: "numeric", month: "long" }) };
  const title = day
    ? t(city ? "{salons} in {city} free on {day}" : "{salons} across Sri Lanka free on {day}", free)
    : t(city ? "{salons} in {city}" : "{salons} across Sri Lanka", place);

  function goTo(next: number) {
    change({ page: next > 1 ? String(next) : "" });
    heading.current?.scrollIntoView({ block: "center" });
  }

  return (
    <div className="mx-auto max-w-6xl px-5 pb-20 pt-8 sm:px-8 sm:pt-12">
      <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne-dark">{t("Find a salon")}</p>
      <h1 className="mt-2 font-serif text-[2.5rem] font-semibold leading-tight text-ink sm:text-[3rem]">{title}</h1>

      <div className="mt-8 grid grid-cols-1 items-start gap-8 lg:grid-cols-[290px_1fr]">
        <SearchFilters
          priceBounds={bounds}
          priceRange={{ min: clamp(draft.min ?? get("min"), bounds.min), max: clamp(draft.max ?? get("max"), bounds.max) }}
          onPriceRangeChange={({ min, max }) =>
            changeSoon({ min: min > bounds.min ? String(min) : "", max: max < bounds.max ? String(max) : "" })
          }
          category={category}
          onCategoryChange={(value) => change({ category: value })}
          cities={result?.cities ?? []}
          city={city}
          onCityChange={(value) => change({ location: value })}
          day={day}
          firstDay={toIsoDate(today)}
          lastDay={toIsoDate(addDays(today, DAYS_AHEAD))}
          onDayChange={(value) => change({ day: value })}
          onClearAll={clearAll}
          hasActiveFilters={hasActiveFilters}
        />

        <div>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
            <SearchInput
              label={t("Search by service or salon")}
              placeholder={t("Haircut, facial, a salon's name")}
              maxLength={100}
              value={typed}
              onChange={(value) => changeSoon({ service: value })}
              className="flex-1"
            />
            <Button variant="secondary" onClick={nearMe} loading={locating}>
              <LocateFixed className="h-4 w-4" aria-hidden /> {t("Near me")}
            </Button>
            <label className="flex items-center gap-2 text-sm text-taupe">
              <span className="whitespace-nowrap">{t("Sort by")}</span>
              <Dropdown
                value={sort}
                onChange={(e) => {
                  if (e.target.value === "distance") return;
                  setHere(null);
                  change({ sort: e.target.value === "name" ? "" : e.target.value });
                }}
                className="w-40"
              >
                {here && <option value="distance">{t("Nearest")}</option>}
                <option value="name">{t("Name")}</option>
                <option value="rating">{t("Best rated")}</option>
                <option value="price-asc">{t("Lowest price")}</option>
                <option value="price-desc">{t("Highest price")}</option>
              </Dropdown>
            </label>
          </div>
          {locationProblem && <p role="alert" className="mt-3 text-sm text-danger">{locationProblem}</p>}

          {error ? (
            <div className="mt-6"><ErrorState message={error} onRetry={() => setAttempt((n) => n + 1)} /></div>
          ) : !result ? (
            <div className="mt-6 space-y-5">
              <Skeleton className="h-[190px] w-full rounded-lg" />
              <Skeleton className="h-[190px] w-full rounded-lg" />
              <Skeleton className="h-[190px] w-full rounded-lg" />
            </div>
          ) : (
            <div aria-busy={loading} className={loading ? "opacity-60 transition-opacity" : "transition-opacity"}>
              <p ref={heading} className="mt-5 text-sm text-taupe" aria-live="polite">
                {t(result.total === 1 ? "{count} salon found" : "{count} salons found", { count: result.total })}
              </p>
              {result.total === 0 ? (
                <EmptyState
                  className="mt-4"
                  icon={SearchX}
                  title={t("No salons match your search")}
                  description={day ? t("Try another day, or clear a filter.") : t("Try another word or city, or widen the price range.")}
                  action={hasActiveFilters ? <button type="button" onClick={clearAll} className="text-sm font-medium text-accent hover:underline">{t("Clear all filters")}</button> : undefined}
                />
              ) : (
                <div className="mt-4 flex flex-col gap-5">
                  {result.salons.map((salon) => (
                    <SearchResultCard key={salon.id} salon={salon} />
                  ))}
                </div>
              )}
              {result.pages > 1 && (
                <nav className="mt-8 flex items-center justify-center gap-4" aria-label={t("Pages of results")}>
                  <Button variant="secondary" disabled={page <= 1} onClick={() => goTo(Math.min(page - 1, result.pages))}>{t("Previous")}</Button>
                  <span className="text-sm text-taupe">{t("Page {page} of {pages}", { page: result.page, pages: result.pages })}</span>
                  <Button variant="secondary" disabled={page >= result.pages} onClick={() => goTo(page + 1)}>{t("Next")}</Button>
                </nav>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
