import type { Metadata } from "next";
import SiteFrame from "@/components/SiteFrame";
import ClientAccount from "@/components/ClientAccount";

export const metadata: Metadata = { title: "My bookings", robots: { index: false, follow: false } };

export default function AccountPage() {
  return (
    <SiteFrame>
      <div className="mx-auto min-h-[60vh] max-w-6xl px-5 py-12 sm:px-8 sm:py-16">
        <h1 className="font-serif text-[2.6rem] font-semibold leading-none text-ink">My bookings</h1>
        <ClientAccount />
      </div>
    </SiteFrame>
  );
}
