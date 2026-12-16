import { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { Inbox } from "lucide-react";
import { cn } from "./cn";

interface EmptyStateProps {
  title: string;
  description?: string;
  action?: ReactNode;
  icon?: LucideIcon;
  className?: string;
  compact?: boolean;
}

export default function EmptyState({ title, description, action, icon: Icon = Inbox, className, compact }: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center rounded-lg border border-dashed border-line bg-card/60 text-center",
        compact ? "gap-2 px-6 py-8" : "gap-3 px-6 py-14",
        className
      )}
    >
      <span className="flex h-12 w-12 items-center justify-center rounded-full bg-champagne-light/70 text-[#7A5E1F] ring-8 ring-champagne-light/30">
        <Icon className="h-5 w-5" aria-hidden />
      </span>
      <p className="mt-1 font-medium text-ink">{title}</p>
      {description && <p className="max-w-sm text-sm leading-relaxed text-taupe">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
