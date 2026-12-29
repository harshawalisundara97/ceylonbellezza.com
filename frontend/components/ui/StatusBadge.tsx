"use client";

import Badge, { BadgeVariant } from "./Badge";
import { useT } from "@/lib/i18n/client";
import { msg } from "@/lib/i18n/core";

/** Single source of truth for status → colour/label across bookings, salons and leads. */
export const STATUS_META: Record<string, { label: string; variant: BadgeVariant }> = {
  pending: { label: msg("Pending"), variant: "warning" },
  confirmed: { label: msg("Confirmed"), variant: "info" },
  completed: { label: msg("Completed"), variant: "success" },
  no_show: { label: msg("No-show"), variant: "neutral" },
  cancelled: { label: msg("Cancelled"), variant: "danger" },
  active: { label: msg("Active"), variant: "success" },
  suspended: { label: msg("Suspended"), variant: "danger" },
  new: { label: msg("New"), variant: "warning" },
  approved: { label: msg("Approved"), variant: "success" },
  rejected: { label: msg("Rejected"), variant: "neutral" },
};

export function statusMeta(status: string) {
  return STATUS_META[status] ?? { label: status.charAt(0).toUpperCase() + status.slice(1), variant: "neutral" as const };
}

export default function StatusBadge({ status, className }: { status: string; className?: string }) {
  const t = useT();
  const meta = statusMeta(status);
  return (
    <Badge variant={meta.variant} dot className={className}>
      {t(meta.label)}
    </Badge>
  );
}
