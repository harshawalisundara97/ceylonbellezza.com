"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  BadgePercent,
  Banknote,
  CalendarDays,
  ChartColumn,
  ExternalLink,
  Images,
  LayoutDashboard,
  FileText,
  Scissors,
  UsersRound,
  Contact,
  KeyRound,
  Package,
  Percent,
  QrCode,
  ReceiptText,
  Store,
  UserCog,
  Wallet,
} from "lucide-react";
import { getToken, clearToken } from "@/lib/adminAuth";
import AppShell, { NavGroup } from "@/components/admin/AppShell";
import { AdminSalonProvider, useAdminSalon } from "@/components/admin/AdminSalonContext";
import { NewBookingsProvider, useNewBookings } from "@/components/admin/NewBookings";
import type { SalonRole } from "@/lib/adminData";
import { buttonClasses } from "@/components/ui/Button";
import { LanguageProvider } from "@/lib/i18n/client";

const NAV: NavGroup[] = [
  { items: [{ href: "/admin", label: "Dashboard", icon: LayoutDashboard, exact: true }] },
  {
    label: "Appointments",
    items: [
      { href: "/admin/bookings", label: "Bookings", icon: CalendarDays },
      { href: "/admin/clients", label: "Clients", icon: Contact },
    ],
  },
  {
    label: "Money",
    items: [
      { href: "/admin/reports", label: "Reports", icon: ChartColumn },
      { href: "/admin/sales", label: "Sales", icon: ReceiptText },
      { href: "/admin/cash", label: "Cash drawer", icon: Banknote },
      { href: "/admin/offers", label: "Offers", icon: BadgePercent },
      { href: "/admin/products", label: "Products", icon: Package },
      { href: "/admin/expenses", label: "Expenses", icon: Wallet },
      { href: "/admin/commission", label: "Commission", icon: Percent },
    ],
  },
  {
    label: "Your salon",
    items: [
      { href: "/admin/profile", label: "Salon profile", icon: Store },
      { href: "/admin/services", label: "Services", icon: Scissors },
      { href: "/admin/staff", label: "Team", icon: UsersRound },
      { href: "/admin/gallery", label: "Gallery", icon: Images },
      { href: "/admin/booking-link", label: "Booking link", icon: QrCode },
      { href: "/admin/content", label: "Page content", icon: FileText },
      { href: "/admin/sign-ins", label: "Who can sign in", icon: UserCog },
    ],
  },
  { label: "You", items: [{ href: "/admin/account", label: "Password and sign-in", icon: KeyRound }] },
];

function SalonIdentity() {
  const { salon } = useAdminSalon();
  const name = salon?.name ?? "Your salon";
  return (
    <div className="mb-1 rounded-md bg-white/[0.05] p-3">
      <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-white/60">Signed in to</p>
      <p className="mt-1 truncate font-serif text-lg font-semibold leading-tight text-white">{name}</p>
      {salon && <p className="truncate text-xs text-white/60">{salon.city}</p>}
    </div>
  );
}

function PublicPageLink() {
  const { salon } = useAdminSalon();
  if (salon?.status !== "active") return null;
  return (
    <Link href={`/salons/${salon.slug}`} target="_blank" className={buttonClasses("secondary", "sm")}>
      <ExternalLink className="h-3.5 w-3.5" aria-hidden />
      <span className="hidden sm:inline">View public page</span>
      <span className="sm:hidden">Public page</span>
    </Link>
  );
}

const STYLIST_PAGES = ["/admin/bookings", "/admin/clients", "/admin/account"];

/** Hides what this person can't use. The API is what enforces it. */
function navFor(role: SalonRole | undefined, waiting: number): NavGroup[] {
  if (role === undefined) return [];
  const allowed = (href: string) =>
    role === "stylist" ? STYLIST_PAGES.includes(href) : role === "owner" || href !== "/admin/sign-ins";
  return NAV.map((group) => ({
    ...group,
    items: group.items
      .filter((item) => allowed(item.href))
      .map((item) => (item.href === "/admin/bookings" ? { ...item, todo: { count: waiting, label: "to answer" } } : item)),
  })).filter((group) => group.items.length > 0);
}

function Console({ children, onLogout }: { children: React.ReactNode; onLogout: () => void }) {
  const { salon } = useAdminSalon();
  const { waiting } = useNewBookings();
  const pathname = usePathname();
  const router = useRouter();
  const elsewhere = salon?.your_role === "stylist" && !STYLIST_PAGES.includes(pathname);

  useEffect(() => {
    if (elsewhere) router.replace("/admin/bookings");
  }, [elsewhere, router]);

  return (
    <AppShell consoleLabel="Salon console" groups={navFor(salon?.your_role, waiting)} identity={<SalonIdentity />} onLogout={onLogout} topBarRight={<PublicPageLink />}>
      {elsewhere ? null : children}
    </AppShell>
  );
}

function AdminPages({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    if (pathname === "/admin/login") {
      setChecked(true);
      return;
    }
    if (!getToken()) {
      router.replace("/admin/login");
      return;
    }
    setChecked(true);
  }, [pathname, router]);

  if (pathname === "/admin/login") {
    return <>{children}</>;
  }

  if (!checked) {
    return <div className="min-h-screen bg-bg" />;
  }

  function handleLogout() {
    clearToken();
    router.push("/admin/login");
  }

  return (
    <AdminSalonProvider>
      <NewBookingsProvider>
        <Console onLogout={handleLogout}>{children}</Console>
      </NewBookingsProvider>
    </AdminSalonProvider>
  );
}

/** The consoles are in English, whatever language a visitor chose on the public site. */
export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <LanguageProvider lang="en">
      <div lang="en" className="contents">
        <AdminPages>{children}</AdminPages>
      </div>
    </LanguageProvider>
  );
}
