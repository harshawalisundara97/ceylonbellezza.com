"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  CalendarDays,
  ExternalLink,
  Images,
  LayoutDashboard,
  FileText,
  Scissors,
  UsersRound,
  Contact,
  KeyRound,
  Store,
} from "lucide-react";
import { getToken, clearToken } from "@/lib/adminAuth";
import AppShell, { NavGroup } from "@/components/admin/AppShell";
import { AdminSalonProvider, useAdminSalon } from "@/components/admin/AdminSalonContext";
import { buttonClasses } from "@/components/ui/Button";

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
    label: "Your salon",
    items: [
      { href: "/admin/profile", label: "Salon profile", icon: Store },
      { href: "/admin/services", label: "Services", icon: Scissors },
      { href: "/admin/staff", label: "Team", icon: UsersRound },
      { href: "/admin/gallery", label: "Gallery", icon: Images },
      { href: "/admin/content", label: "Page content", icon: FileText },
    ],
  },
  { label: "You", items: [{ href: "/admin/account", label: "Password and sign-in", icon: KeyRound }] },
];

function SalonIdentity() {
  const { salon } = useAdminSalon();
  const name = salon?.name ?? "Your salon";
  return (
    <div className="mb-1 rounded-md bg-white/[0.05] p-3">
      <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-white/40">Signed in to</p>
      <p className="mt-1 truncate font-serif text-lg font-semibold leading-tight text-white">{name}</p>
      {salon && <p className="truncate text-xs text-white/50">{salon.city}</p>}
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

export default function AdminLayout({ children }: { children: React.ReactNode }) {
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
      <AppShell
        consoleLabel="Salon console"
        groups={NAV}
        identity={<SalonIdentity />}
        onLogout={handleLogout}
        topBarRight={<PublicPageLink />}
      >
        {children}
      </AppShell>
    </AdminSalonProvider>
  );
}
