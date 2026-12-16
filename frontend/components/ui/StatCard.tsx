import { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { cn } from "./cn";

interface StatCardProps {
  label: string;
  value: ReactNode;
  icon?: LucideIcon;
  /** Short qualifier shown under the value, e.g. "3 still pending". */
  detail?: ReactNode;
  tone?: "default" | "forest";
  className?: string;
}

export default function StatCard({ label, value, icon: Icon, detail, tone = "default", className }: StatCardProps) {
  const forest = tone === "forest";
  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-lg border p-5",
        forest ? "border-forest bg-forest text-white shadow-md" : "border-line/80 bg-card shadow-xs",
        className
      )}
    >
      {forest && <span className="absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-champagne/70 to-transparent" aria-hidden />}
      <div className="flex items-center justify-between gap-3">
        <p className={cn("text-[13px] font-medium", forest ? "text-white/70" : "text-taupe")}>{label}</p>
        {Icon && (
          <span
            className={cn(
              "flex h-8 w-8 items-center justify-center rounded-sm",
              forest ? "bg-white/10 text-champagne" : "bg-surface text-accent"
            )}
          >
            <Icon className="h-4 w-4" aria-hidden />
          </span>
        )}
      </div>
      <p className={cn("mt-3 font-serif text-[2.5rem] font-semibold leading-none tabular", forest ? "text-white" : "text-ink")}>
        {value}
      </p>
      {detail && <p className={cn("mt-2 text-xs", forest ? "text-white/60" : "text-taupe")}>{detail}</p>}
    </div>
  );
}
