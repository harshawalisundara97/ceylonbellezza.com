import type { Metadata } from "next";
import SiteFrame from "@/components/SiteFrame";
import ClientBookingPanel from "@/components/ClientBookingPanel";
import { getT } from "@/lib/i18n/server";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    title: t("Your booking"),
    robots: { index: false, follow: false },
  };
}

export default function BookingPage() {
  return (
    <SiteFrame>
      <div className="mx-auto min-h-[60vh] max-w-2xl px-5 py-12 sm:px-8 sm:py-16">
        <ClientBookingPanel />
      </div>
    </SiteFrame>
  );
}
