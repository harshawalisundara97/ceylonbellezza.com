"use client";

import { createContext, ReactNode, useContext, useEffect, useState } from "react";
import { getSalons } from "@/lib/api";
import { getToken } from "@/lib/adminAuth";
import { readJwtClaims } from "@/lib/jwt";
import type { SalonSummary } from "@/lib/types";

interface AdminSalonValue {
  salonId: string | null;
  /** The signed-in salon's public listing, when it is active and listed. */
  salon: SalonSummary | null;
}

const AdminSalonContext = createContext<AdminSalonValue>({ salonId: null, salon: null });

export function AdminSalonProvider({ children }: { children: ReactNode }) {
  const [value, setValue] = useState<AdminSalonValue>({ salonId: null, salon: null });

  useEffect(() => {
    const claims = readJwtClaims(getToken());
    const salonId = typeof claims?.salon_id === "string" ? claims.salon_id : null;
    setValue({ salonId, salon: null });
    if (!salonId) return;
    getSalons()
      .then((salons) => setValue({ salonId, salon: salons.find((s) => s.id === salonId) ?? null }))
      .catch(() => undefined);
  }, []);

  return <AdminSalonContext.Provider value={value}>{children}</AdminSalonContext.Provider>;
}

export function useAdminSalon(): AdminSalonValue {
  return useContext(AdminSalonContext);
}
