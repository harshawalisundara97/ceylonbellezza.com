"use client";

import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { adminFetch } from "@/lib/adminApi";
import type { SalonProfile } from "@/lib/adminData";

interface AdminSalonValue {
  /** The signed-in salon, once loaded. */
  salon: SalonProfile | null;
  setSalon: (salon: SalonProfile) => void;
}

const AdminSalonContext = createContext<AdminSalonValue>({ salon: null, setSalon: () => undefined });

export function AdminSalonProvider({ children }: { children: ReactNode }) {
  const [salon, setSalonState] = useState<SalonProfile | null>(null);
  const setSalon = useCallback((next: SalonProfile) => setSalonState(next), []);

  // Tried again on the next page if it failed, e.g. while a temporary password still had to be changed.
  const pathname = usePathname();
  const loaded = salon !== null;
  useEffect(() => {
    if (loaded) return;
    adminFetch<SalonProfile>("/dashboard/salon")
      .then(setSalonState)
      .catch(() => undefined); // the pages report their own loading problems
  }, [loaded, pathname]);

  return <AdminSalonContext.Provider value={{ salon, setSalon }}>{children}</AdminSalonContext.Provider>;
}

export function useAdminSalon(): AdminSalonValue {
  return useContext(AdminSalonContext);
}
