import Badge, { BadgeVariant } from "./Badge";

/** Single source of truth for status → colour/label across bookings, salons and leads. */
export const STATUS_META: Record<string, { label: string; variant: BadgeVariant }> = {
  pending: { label: "Pending", variant: "warning" },
  confirmed: { label: "Confirmed", variant: "info" },
  completed: { label: "Completed", variant: "success" },
  no_show: { label: "No-show", variant: "neutral" },
  cancelled: { label: "Cancelled", variant: "danger" },
  active: { label: "Active", variant: "success" },
  suspended: { label: "Suspended", variant: "danger" },
  new: { label: "New", variant: "warning" },
  approved: { label: "Approved", variant: "success" },
  rejected: { label: "Rejected", variant: "neutral" },
};

export function statusMeta(status: string) {
  return STATUS_META[status] ?? { label: status.charAt(0).toUpperCase() + status.slice(1), variant: "neutral" as const };
}

export default function StatusBadge({ status, className }: { status: string; className?: string }) {
  const meta = statusMeta(status);
  return (
    <Badge variant={meta.variant} dot className={className}>
      {meta.label}
    </Badge>
  );
}
