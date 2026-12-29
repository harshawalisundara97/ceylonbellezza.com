import type { Metadata } from "next";
import { Suspense } from "react";
import SiteFrame from "@/components/SiteFrame";
import SearchResults from "@/components/SearchResults";

export const metadata: Metadata = {
  title: "Find a salon",
  description: "Search salons, barbers and spas across Sri Lanka by service, city, price and free day.",
  alternates: { canonical: "/search" }, // one page, however it is filtered
};

export default function SearchPage() {
  return (
    <SiteFrame>
      <Suspense fallback={null}>
        <SearchResults />
      </Suspense>
    </SiteFrame>
  );
}
