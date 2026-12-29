import type { Metadata } from "next";
import { Cormorant_Garamond, DM_Mono, DM_Sans } from "next/font/google";
import "./globals.css";
import { ToastProvider } from "@/components/ui/Toast";
import { siteUrl } from "@/lib/site";
import ChatWidget from "@/components/ChatWidget";
import { LanguageProvider } from "@/lib/i18n/client";
import { getLanguage, getT, offeredLanguages } from "@/lib/i18n/server";

const cormorant = Cormorant_Garamond({
  subsets: ["latin"],
  weight: ["500", "600", "700"],
  style: ["normal", "italic"],
  variable: "--font-display",
  display: "swap",
});

const dmMono = DM_Mono({
  subsets: ["latin"],
  weight: ["400", "500"],
  variable: "--font-mono",
  display: "swap",
});

const dmSans = DM_Sans({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-body",
  display: "swap",
});

export async function generateMetadata(): Promise<Metadata> {
  const t = await getT();
  return {
    metadataBase: new URL(siteUrl()),
    title: { default: t("Ceylon Bellezza — Book salons across Sri Lanka"), template: "%s · Ceylon Bellezza" },
    description: t("Discover salons, barbers and spas across Sri Lanka, compare services and prices, and book an appointment online."),
  };
}

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  const { lang, messages } = await getLanguage();
  return (
    <html lang={lang} className={`${cormorant.variable} ${dmSans.variable} ${dmMono.variable}`}>
      <body className="min-h-screen bg-bg font-sans text-ink">
        <LanguageProvider lang={lang} messages={messages} offered={offeredLanguages()}>
          <ToastProvider>
            {children}
            <ChatWidget />
          </ToastProvider>
        </LanguageProvider>
      </body>
    </html>
  );
}
