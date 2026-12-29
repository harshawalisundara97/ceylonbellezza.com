import { MapPin, Scissors, UsersRound } from "lucide-react";
import { SalonDetail } from "@/lib/types";
import { categoryLabel, salonCover } from "@/lib/salonMeta";
import FavouriteButton from "./FavouriteButton";
import Stars from "@/components/ui/Stars";
import SmartImage from "@/components/ui/SmartImage";
import { getT } from "@/lib/i18n/server";

export default async function SalonHero({ salon }: { salon: SalonDetail }) {
  const t = await getT();
  const cover = salonCover(salon);
  // Use the salon's own photos: its cover first, then its gallery.
  const photos = [
    ...(cover ? [{ id: "cover", image_url: cover, caption: salon.name }] : []),
    ...salon.gallery,
  ].slice(0, 5);
  const extra = Math.max(0, salon.gallery.length + (cover ? 1 : 0) - photos.length);

  return (
    <section className="mx-auto max-w-6xl px-5 pt-6 sm:px-8 sm:pt-8">
      {photos.length >= 3 ? (
        <div className="grid h-[280px] grid-cols-2 gap-2 overflow-hidden rounded-xl sm:h-[420px] sm:grid-cols-[2fr_1fr_1fr] sm:grid-rows-2">
          {photos.map((photo, index) => (
            <div key={photo.id} className={`relative ${index === 0 ? "col-span-2 row-span-2 sm:col-span-1" : index > 2 ? "hidden sm:block" : "hidden sm:block"}`}>
              <SmartImage src={photo.image_url} alt={photo.caption || salon.name} className="h-full w-full" eager={index === 0} />
              {index === photos.length - 1 && extra > 0 && (
                <a href="#gallery" className="absolute inset-0 flex items-center justify-center bg-forest/55 text-sm font-semibold text-white transition-colors hover:bg-forest/65">
                  {t(extra === 1 ? "+{count} more photo" : "+{count} more photos", { count: extra })}
                </a>
              )}
            </div>
          ))}
        </div>
      ) : (
        <SmartImage src={photos[0]?.image_url ?? null} alt={salon.name} fallbackLabel={salon.name} eager className="h-[240px] w-full rounded-xl sm:h-[360px]" />
      )}

      <div className="mt-7 flex flex-col gap-5 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-taupe">
            <span className="rounded-pill bg-accent-light px-2.5 py-0.5 text-xs font-medium text-accent">{t(categoryLabel(salon.category))}</span>
            <span className="inline-flex items-center gap-1"><MapPin className="h-3.5 w-3.5" aria-hidden />{salon.address}, {salon.city}</span>
          </p>
          <h1 className="mt-3 font-serif text-[2.8rem] font-semibold leading-[1] text-ink sm:text-[3.6rem]">{salon.name}</h1>
          <p className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-sm text-taupe">
            <span className="inline-flex items-center gap-1.5"><Scissors className="h-4 w-4" aria-hidden />{t(salon.services.length === 1 ? "{count} service" : "{count} services", { count: salon.services.length })}</span>
            {salon.rating !== null && (
              <a href="#reviews" className="inline-flex items-center gap-1.5 hover:text-ink">
                <Stars rating={salon.rating} /> {salon.rating.toFixed(1)} ({salon.review_count})
              </a>
            )}
            {salon.staff.length > 0 && (
              <span className="inline-flex items-center gap-1.5"><UsersRound className="h-4 w-4" aria-hidden />{t("{count} on the team", { count: salon.staff.length })}</span>
            )}
          </p>
        </div>
        <div className="flex flex-col gap-3 sm:flex-row">
          <FavouriteButton slug={salon.slug} />
          {salon.takes_online_bookings && (
            <a href="#book" className="inline-flex h-12 items-center justify-center rounded-pill bg-accent px-7 text-[15px] font-semibold text-white shadow-xs transition-colors hover:bg-accent/90">
              {t("Book an appointment")}
            </a>
          )}
        </div>
      </div>

      <nav className="sticky top-16 z-30 -mx-5 mt-8 overflow-x-auto border-b border-line/80 bg-bg/90 px-5 backdrop-blur-md no-scrollbar sm:top-[72px] sm:-mx-8 sm:px-8" aria-label={t("Salon sections")}>
        <ul className="flex gap-7 text-sm font-medium text-taupe">
          {[
            { href: "#services", label: t("Services"), show: true },
            { href: "#team", label: t("Team"), show: salon.staff.length > 0 },
            { href: "#gallery", label: t("Gallery"), show: salon.gallery.length > 0 },
            { href: "#reviews", label: t("Reviews"), show: salon.rating !== null },
            { href: "#about", label: t("About"), show: Boolean(salon.content.about_us || salon.content.contact_info) },
            { href: "#book", label: t("Book"), show: salon.takes_online_bookings },
          ]
            .filter((l) => l.show)
            .map((l) => (
              <li key={l.href}>
                <a href={l.href} className="inline-block whitespace-nowrap border-b-2 border-transparent py-3.5 transition-colors hover:border-champagne hover:text-ink">
                  {l.label}
                </a>
              </li>
            ))}
        </ul>
      </nav>
    </section>
  );
}
