import { ReactNode } from "react";
import { cn } from "./cn";

export type BadgeVariant = "success" | "warning" | "danger" | "info" | "neutral" | "accent" | "champagne";

const VARIANT: Record<BadgeVariant, string> = {
  success: "bg-success-light text-success ring-success/15",
  warning: "bg-warning-light text-warning ring-warning/15",
  danger: "bg-danger-light text-danger ring-danger/15",
  info: "bg-info-light text-info ring-info/15",
  neutral: "bg-surface text-taupe ring-line",
  accent: "bg-accent-light text-accent ring-accent/15",
  champagne: "bg-champagne-light text-[#7A5E1F] ring-champagne/25",
};

const DOT: Record<BadgeVariant, string> = {
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  info: "bg-info",
  neutral: "bg-taupe",
  accent: "bg-accent",
  champagne: "bg-champagne",
};

interface BadgeProps {
  variant: BadgeVariant;
  children: ReactNode;
  dot?: boolean;
  className?: string;
}

export default function Badge({ variant, children, dot = false, className }: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 whitespace-nowrap rounded-pill px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset",
        VARIANT[variant],
        className
      )}
    >
      {dot && <span className={cn("h-1.5 w-1.5 rounded-full", DOT[variant])} aria-hidden />}
      {children}
    </span>
  );
}
