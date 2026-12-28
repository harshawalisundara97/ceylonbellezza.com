import type { Metadata } from "next";
import Header from "@/components/Header";
import Footer from "@/components/Footer";
import ClientBookingPanel from "@/components/ClientBookingPanel";

export const metadata: Metadata = {
  title: "Your booking",
  robots: { index: false, follow: false },
};

export default function BookingPage() {
  return (
    <main>
      <Header />
      <div className="mx-auto min-h-[60vh] max-w-2xl px-5 py-12 sm:px-8 sm:py-16">
        <ClientBookingPanel />
      </div>
      <Footer />
    </main>
  );
}
