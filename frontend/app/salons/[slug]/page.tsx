import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getReviews, getSalonBySlug } from "@/lib/api";
import { categoryLabel, salonCover } from "@/lib/salonMeta";
import { salonStructuredData } from "@/lib/structuredData";
import SiteFrame from "@/components/SiteFrame";
import SalonHero from "@/components/SalonHero";
import OfferList from "@/components/OfferList";
import ServiceList from "@/components/ServiceList";
import StaffList from "@/components/StaffList";
import GalleryGrid from "@/components/GalleryGrid";
import ReviewList from "@/components/ReviewList";
import AboutContact from "@/components/AboutContact";
import CountOpening from "@/components/CountOpening";
import BookingForm from "@/components/BookingForm";
import SalonRightRail from "@/components/SalonRightRail";
import Reveal from "@/components/ui/Reveal";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const t = await getT();
  const { slug } = await params;
  const salon = await getSalonBySlug(slug).catch(() => null);
  if (!salon) return { title: t("Salon not found") };
  const title = `${salon.name}, ${salon.city}`;
  const description = t(
    salon.takes_online_bookings
      ? "{kind} salon in {city}. See services, prices and the team, and book online."
      : "{kind} salon in {city}. See services, prices and the team.",
    { kind: t(categoryLabel(salon.category)), city: salon.city }
  );
  const cover = salonCover(salon);
  return {
    title,
    description,
    alternates: { canonical: `/salons/${salon.slug}` },
    openGraph: { title, description, url: `/salons/${salon.slug}`, siteName: "Ceylon Bellezza", images: [cover ?? "/opengraph-image"] },
  };
}

export default async function SalonPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const salon = await getSalonBySlug(slug);

  if (!salon) {
    notFound();
  }

  // The page is useful without them, so a failure here must not take it down.
  const reviews = salon.rating !== null ? await getReviews(slug).catch(() => null) : null;

  return (
    <SiteFrame>
      <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: salonStructuredData(salon) }} />
      <CountOpening slug={salon.slug} />
      <SalonHero salon={salon} />
      <div className="mx-auto max-w-6xl px-5 pb-16 sm:px-8">
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-[1fr_330px] lg:gap-14">
          <div className="min-w-0">
            {salon.promotions.length + salon.packages.length > 0 && <OfferList promotions={salon.promotions} packages={salon.packages} />}
            <Reveal>
              <ServiceList services={salon.services} bookable={salon.takes_online_bookings} />
            </Reveal>
            {salon.staff.length > 0 && (
              <Reveal>
                <StaffList staff={salon.staff} />
              </Reveal>
            )}
            {salon.gallery.length > 0 && (
              <Reveal>
                <GalleryGrid items={salon.gallery} />
              </Reveal>
            )}
            {reviews && reviews.total > 0 && salon.rating !== null && (
              <ReviewList slug={salon.slug} rating={salon.rating} initial={reviews} />
            )}
            <Reveal>
              <AboutContact content={salon.content} />
            </Reveal>
            {salon.takes_online_bookings && (
              <div className="border-t border-line/70">
                <BookingForm salon={salon} />
              </div>
            )}
          </div>
          <div className="pt-10">
            <SalonRightRail salon={salon} />
          </div>
        </div>
      </div>
    </SiteFrame>
  );
}
