import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getSalonBySlug } from "@/lib/api";
import { categoryLabel } from "@/lib/salonMeta";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import SalonHero from "@/components/SalonHero";
import ServiceList from "@/components/ServiceList";
import StaffList from "@/components/StaffList";
import GalleryGrid from "@/components/GalleryGrid";
import AboutContact from "@/components/AboutContact";
import BookingForm from "@/components/BookingForm";
import SalonRightRail from "@/components/SalonRightRail";
import Reveal from "@/components/ui/Reveal";

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }): Promise<Metadata> {
  const { slug } = await params;
  const salon = await getSalonBySlug(slug).catch(() => null);
  if (!salon) return { title: "Salon not found" };
  return {
    title: `${salon.name}, ${salon.city}`,
    description: `${categoryLabel(salon.category)} salon in ${salon.city}. See services, prices and the team${salon.takes_online_bookings ? ", and book online" : ""}.`,
  };
}

export default async function SalonPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const salon = await getSalonBySlug(slug);

  if (!salon) {
    notFound();
  }

  return (
    <main>
      <Header />
      <SalonHero salon={salon} />
      <div className="mx-auto max-w-6xl px-5 pb-16 sm:px-8">
        <div className="grid grid-cols-1 gap-10 lg:grid-cols-[1fr_330px] lg:gap-14">
          <div className="min-w-0">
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
      <Footer />
    </main>
  );
}
