import Link from "next/link";
import { SearchX } from "lucide-react";
import SiteFrame from "@/components/SiteFrame";
import { getT } from "@/lib/i18n/server";

export default async function SalonNotFound() {
  const t = await getT();
  return (
    <SiteFrame>
      <section className="flex min-h-[60vh] flex-col items-center justify-center px-6 py-20 text-center">
        <span className="flex h-14 w-14 items-center justify-center rounded-full bg-champagne-light text-[#7A5E1F]">
          <SearchX className="h-6 w-6" aria-hidden />
        </span>
        <h1 className="mt-5 font-serif text-[2.6rem] font-semibold leading-none text-ink">{t("Salon not found")}</h1>
        <p className="mt-3 max-w-sm text-taupe">{t("This salon doesn’t exist or isn’t taking bookings right now.")}</p>
        <Link href="/search" className="mt-7 inline-flex h-11 items-center rounded-pill bg-accent px-6 text-sm font-semibold text-white hover:bg-accent/90">
          {t("Browse all salons")}
        </Link>
      </section>
    </SiteFrame>
  );
}
