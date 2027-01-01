"use client";

import { createContext, ReactNode, useCallback, useContext, useEffect, useRef, useState } from "react";
import { quietAdminFetch } from "@/lib/adminApi";
import { useAdminSalon } from "./AdminSalonContext";
import { useToast } from "@/components/ui/Toast";

const EVERY_MS = 30_000;

interface NewBookingsAnswer {
  waiting: number;
  arrived: number;
  latest: string;
}

interface NewBookingsValue {
  /** Requests that need an answer. */
  waiting: number;
  /** Goes up each time clients have booked or moved something, so a page can load it. */
  arrivals: number;
  /** Count again now, e.g. after answering one. */
  recount: () => void;
}

const NewBookingsContext = createContext<NewBookingsValue>({ waiting: 0, arrivals: 0, recount: () => undefined });

/** Asks for new online bookings while the console is on screen, and says so when there are any. */
export function NewBookingsProvider({ children }: { children: ReactNode }) {
  const { salon } = useAdminSalon();
  const { showToast } = useToast();
  const [waiting, setWaiting] = useState(0);
  const [arrivals, setArrivals] = useState(0);
  const latest = useRef<string | null>(null);
  const asking = useRef(false);
  const askAgain = useRef(false);
  const ready = salon !== null;

  const recount = useCallback(async () => {
    if (!ready || document.hidden) return;
    if (asking.current) {
      askAgain.current = true; // the answer on its way may be out of date
      return;
    }
    asking.current = true;
    do {
      askAgain.current = false;
      const since = latest.current ? `?since=${encodeURIComponent(latest.current)}` : "";
      const news = await quietAdminFetch<NewBookingsAnswer>(`/dashboard/bookings/new${since}`);
      if (!news) continue;
      latest.current = news.latest;
      setWaiting(news.waiting);
      if (news.arrived > 0) {
        setArrivals((n) => n + 1);
        showToast(news.arrived === 1 ? "A client booked or moved an appointment online" : `Clients booked or moved ${news.arrived} appointments online`, "info");
      }
    } while (askAgain.current);
    asking.current = false;
  }, [ready, showToast]);

  useEffect(() => {
    recount();
    const timer = setInterval(recount, EVERY_MS);
    document.addEventListener("visibilitychange", recount);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", recount);
    };
  }, [recount]);

  return <NewBookingsContext.Provider value={{ waiting, arrivals, recount }}>{children}</NewBookingsContext.Provider>;
}

export function useNewBookings(): NewBookingsValue {
  return useContext(NewBookingsContext);
}
