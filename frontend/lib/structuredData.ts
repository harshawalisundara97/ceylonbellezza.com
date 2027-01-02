import { salonCover } from "./salonMeta";
import { siteUrl } from "./site";
import type { SalonDetail } from "./types";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

/** schema.org facts about a salon for search engines, ready to put in a script tag. Only what the page itself shows. */
export function salonStructuredData(salon: SalonDetail): string {
  const url = `${siteUrl()}/salons/${salon.slug}`;
  const cover = salonCover(salon);
  const data = {
    "@context": "https://schema.org",
    "@type": "BeautySalon",
    "@id": url,
    url,
    name: salon.name,
    address: { "@type": "PostalAddress", streetAddress: salon.address, addressLocality: salon.city, addressCountry: "LK" },
    telephone: salon.phone || undefined,
    image: cover ? new URL(cover, siteUrl()).href : undefined,
    geo:
      salon.latitude !== null && salon.longitude !== null
        ? { "@type": "GeoCoordinates", latitude: salon.latitude, longitude: salon.longitude }
        : undefined,
    openingHoursSpecification: salon.opening_hours.map((day) => ({
      "@type": "OpeningHoursSpecification", dayOfWeek: DAYS[day.day_of_week], opens: day.start_time, closes: day.end_time,
    })),
    aggregateRating:
      salon.rating !== null ? { "@type": "AggregateRating", ratingValue: salon.rating, reviewCount: salon.review_count } : undefined,
    makesOffer: salon.services.flatMap(({ name, price, options }) =>
      (options.length > 0 ? options.map((option) => ({ name: `${name} (${option.name})`, price: option.price })) : [{ name, price }]).map((offer) => ({
        "@type": "Offer", price: offer.price, priceCurrency: "LKR", itemOffered: { "@type": "Service", name: offer.name },
      }))
    ),
  };
  // Salons write some of this, and "</script>" in a name must not end the tag.
  return JSON.stringify(data).replace(/</g, "\\u003c");
}
