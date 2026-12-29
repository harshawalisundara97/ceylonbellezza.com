"use client";

import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";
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

  useEffect(() => {
    adminFetch<SalonProfile>("/dashboard/salon")
      .then(setSalonState)
      .catch(() => undefined); // the pages report their own loading problems
  }, []);

  return <AdminSalonContext.Provider value={{ salon, setSalon }}>{children}</AdminSalonContext.Provider>;
}

export function useAdminSalon(): AdminSalonValue {
  return useContext(AdminSalonContext);
}
