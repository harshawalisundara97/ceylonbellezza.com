"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { MessageSquareQuote, Building2, ChartColumn, History, Inbox, KeyRound, ServerCog } from "lucide-react";
import { getToken, clearToken } from "@/lib/platformAuth";
import AppShell, { NavGroup } from "@/components/admin/AppShell";
import { LanguageProvider } from "@/lib/i18n/client";

const NAV: NavGroup[] = [
  {
    label: "Marketplace",
    items: [
      { href: "/platform", label: "Salons", icon: Building2, exact: true },
      { href: "/platform/leads", label: "Partner requests", icon: Inbox },
      { href: "/platform/reviews", label: "Reviews", icon: MessageSquareQuote },
      { href: "/platform/reports", label: "Reports", icon: ChartColumn },
      { href: "/platform/activity", label: "Activity", icon: History },
      { href: "/platform/system", label: "System", icon: ServerCog },
    ],
  },
  { label: "You", items: [{ href: "/platform/account", label: "Password and sign-in", icon: KeyRound }] },
];

function PlatformIdentity() {
  return (
    <div className="mb-1 rounded-md bg-white/[0.05] p-3">
      <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-white/60">Signed in as</p>
      <p className="mt-1 font-serif text-lg font-semibold leading-tight text-white">Platform admin</p>
    </div>
  );
}

function PlatformPages({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    if (pathname === "/platform/login") {
      setChecked(true);
      return;
    }
    if (!getToken()) {
      router.replace("/platform/login");
      return;
    }
    setChecked(true);
  }, [pathname, router]);

  if (pathname === "/platform/login") {
    return <>{children}</>;
  }

  if (!checked) {
    return <div className="min-h-screen bg-bg" />;
  }

  function handleLogout() {
    clearToken();
    router.push("/platform/login");
  }

  return (
    <AppShell consoleLabel="Platform console" groups={NAV} identity={<PlatformIdentity />} onLogout={handleLogout}>
      {children}
    </AppShell>
  );
}

/** The consoles are in English, whatever language a visitor chose on the public site. */
export default function PlatformLayout({ children }: { children: React.ReactNode }) {
  return (
    <LanguageProvider lang="en">
      <div lang="en" className="contents">
        <PlatformPages>{children}</PlatformPages>
      </div>
    </LanguageProvider>
  );
}
