import Link from "next/link";
import { ArrowRight, CalendarCheck2, Images, Scissors, UsersRound } from "lucide-react";
import { getSalons } from "@/lib/api";
import type { SalonSummary } from "@/lib/types";
import { STOCK } from "@/lib/images";
import SalonDirectory from "@/components/SalonDirectory";
import Hero from "@/components/Hero";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import SmartImage from "@/components/ui/SmartImage";
import Reveal from "@/components/ui/Reveal";

const STEPS = [
  { title: "Find your salon", text: "Search by name, city or who it's for, and compare starting prices side by side." },
  { title: "Choose service and stylist", text: "See every service with its length and price, and pick the person you'd like, or anyone available." },
  { title: "Book and get confirmed", text: "Choose a time that suits you. The salon confirms your appointment, and you pay at the salon." },
];

const OWNER_FEATURES = [
  { icon: CalendarCheck2, text: "A day calendar for your whole team" },
  { icon: Scissors, text: "Your service menu with prices and lengths" },
  { icon: UsersRound, text: "Team profiles and working hours" },
  { icon: Images, text: "A gallery and page that shows off your work" },
];

export default async function HomePage() {
  let salons: SalonSummary[] = [];
  try {
    salons = await getSalons();
  } catch {
    salons = [];
  }

  const cityCounts = new Map<string, number>();
  for (const s of salons) cityCounts.set(s.city, (cityCounts.get(s.city) ?? 0) + 1);
  const cities = Array.from(cityCounts.keys()).sort();
  const prices = salons.map((s) => s.starting_price).filter((p): p is number => p != null);
  const lowestPrice = prices.length ? Math.min(...prices) : null;

  return (
    <main>
      <Header />
      <Hero salonCount={salons.length} cities={cities} lowestPrice={lowestPrice} />

      {cities.length > 0 && (
        <section className="mx-auto max-w-6xl px-5 pt-6 sm:px-8" aria-label="Browse by city">
          <div className="flex flex-wrap items-center gap-2">
            <span className="mr-2 text-sm text-taupe">Browse by city</span>
            {cities.map((city) => (
              <Link
                key={city}
                href={`/search?location=${encodeURIComponent(city)}`}
                className="inline-flex items-center gap-2 rounded-pill border border-line bg-card px-4 py-2 text-sm text-ink shadow-xs transition-colors hover:border-accent/40 hover:text-accent"
              >
                {city}
                <span className="font-mono text-xs text-taupe">{cityCounts.get(city)}</span>
              </Link>
            ))}
          </div>
        </section>
      )}

      <SalonDirectory initialSalons={salons} />

      {/* How booking works: a real three-step sequence */}
      <section className="border-y border-line/60 bg-surface/60">
        <div className="mx-auto max-w-6xl px-5 py-16 sm:px-8 sm:py-20">
          <Reveal>
            <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne">Booking, simply</p>
            <h2 className="mt-2 max-w-xl font-serif text-[2.5rem] font-semibold leading-[1.05] text-ink">From browsing to booked in three steps</h2>
            <ol className="mt-10 grid gap-8 md:grid-cols-3">
              {STEPS.map((step, i) => (
                <li key={step.title} className="relative border-t border-line pt-6">
                  <span className="absolute -top-px left-0 h-px w-14 bg-accent" aria-hidden />
                  <span className="font-serif text-5xl font-semibold italic leading-none text-champagne">{i + 1}</span>
                  <h3 className="mt-4 text-lg font-semibold text-ink">{step.title}</h3>
                  <p className="mt-2 text-[15px] leading-relaxed text-taupe">{step.text}</p>
                </li>
              ))}
            </ol>
          </Reveal>
        </div>
      </section>

      {/* For salon owners */}
      <section className="mx-auto max-w-6xl px-5 py-16 sm:px-8 sm:py-24">
        <Reveal>
          <div className="grid overflow-hidden rounded-xl bg-forest text-white shadow-lg lg:grid-cols-[1fr_1.1fr]">
            <div className="relative min-h-[260px]">
              <SmartImage src={STOCK.join.src} alt={STOCK.join.alt} className="absolute inset-0 h-full w-full" />
              <div className="absolute inset-0 bg-gradient-to-r from-transparent to-forest/40" aria-hidden />
            </div>
            <div className="relative p-8 sm:p-12">
              <span className="absolute inset-y-0 left-0 w-px bg-gradient-to-b from-transparent via-champagne/50 to-transparent" aria-hidden />
              <p className="text-2xs font-semibold uppercase tracking-[0.18em] text-champagne">For salon owners</p>
              <h2 className="mt-3 font-serif text-[2.4rem] font-semibold leading-[1.05]">Bring your salon online, and keep every booking in one place.</h2>
              <ul className="mt-7 grid gap-3 sm:grid-cols-2">
                {OWNER_FEATURES.map(({ icon: Icon, text }) => (
                  <li key={text} className="flex items-start gap-3 text-sm text-white/80">
                    <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-sm bg-white/10 text-champagne">
                      <Icon className="h-4 w-4" aria-hidden />
                    </span>
                    <span className="pt-1.5">{text}</span>
                  </li>
                ))}
              </ul>
              <div className="mt-9 flex flex-wrap items-center gap-3">
                <Link href="/join" className="inline-flex h-12 items-center gap-2 rounded-pill bg-champagne px-6 text-[15px] font-semibold text-forest transition-colors hover:bg-champagne/90">
                  List your salon <ArrowRight className="h-4 w-4" aria-hidden />
                </Link>
                <Link href="/admin/login" className="inline-flex h-12 items-center rounded-pill px-5 text-[15px] font-medium text-white/80 hover:text-white">
                  Already listed? Sign in
                </Link>
              </div>
            </div>
          </div>
        </Reveal>
      </section>

      <Footer />
    </main>
  );
}
