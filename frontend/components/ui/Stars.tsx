"use client";

import { Star } from "lucide-react";
import { cn } from "./cn";
import { useT } from "@/lib/i18n/client";

/** A rating as stars, read out as "4.5 out of 5". */
export default function Stars({ rating, className }: { rating: number; className?: string }) {
  const t = useT();
  return (
    <span role="img" aria-label={t("{rating} out of 5", { rating })} className={cn("inline-flex gap-0.5 text-champagne-dark", className)}>
      {[1, 2, 3, 4, 5].map((n) => (
        <Star key={n} className={cn("h-4 w-4", n <= Math.round(rating) ? "fill-current" : "opacity-40")} aria-hidden />
      ))}
    </span>
  );
}
