"use client";

import { useCallback, useEffect, useState } from "react";
import { History } from "lucide-react";
import { platformFetch, PlatformApiError } from "@/lib/platformApi";
import { formatWhen } from "@/lib/salonTime";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";

interface Entry {
  id: number;
  at: string;
  actor_role: string;
  actor_email: string;
  salon_name: string | null;
  action: string;
  target: string;
  changes: Record<string, [string, string]>;
}

const PAGE_SIZE = 50;

const ACTION_LABEL: Record<string, string> = {
  "salon.created": "Added salon",
  "salon.status": "Changed salon status",
  "salon.features": "Changed salon features",
  "booking.created": "Added booking",
  "booking.moved": "Moved booking",
  "partner_request.approved": "Approved partner request",
  "partner_request.declined": "Declined partner request",
  "service.created": "Added service",
  "service.changed": "Changed service",
  "service.deleted": "Deleted service",
  "staff.created": "Added team member",
  "staff.changed": "Changed team member",
  "staff.deleted": "Deleted team member",
  "staff.hours_changed": "Changed working hours",
  "hours.changed": "Changed opening hours",
  "booking_rules.changed": "Changed booking rules",
  "tax.changed": "Changed the tax on receipts",
  "tax.removed": "Removed a planned tax change",
  "sign_in.added": "Added sign-in",
  "sign_in.role": "Changed access",
  "sign_in.password": "Gave a temporary password",
  "sign_in.invited": "Sent a new invitation",
  "sign_in.removed": "Removed sign-in",
  "cash.opened": "Opened the cash drawer",
  "cash.moved": "Put money in or took money out of the cash drawer",
  "cash.closed": "Closed the cash drawer",
  "expense.added": "Added an expense",
  "expense.changed": "Changed an expense",
  "expense.deleted": "Deleted an expense",
  "commission.rate": "Changed a commission rate",
  "client.notes": "Changed notes on a client",
  "client.exported": "Downloaded a client's data",
  "client.erased": "Deleted a client's data",
  "salon.exported": "Downloaded the salon's data",
  "salon.erased": "Deleted salon",
  "client.merged": "Joined two client records",
  "clients.imported": "Brought clients from a spreadsheet",
  "services.imported": "Brought services from a spreadsheet",
  "product.created": "Added product",
  "product.changed": "Changed product",
  "product.stock": "Changed stock",
  "product.archived": "Archived product",
  "product.restored": "Restored product",
  "sale.recorded": "Recorded a sale",
  "sale.cancelled": "Undid a sale without payment",
  "promotion.created": "Added promotion",
  "promotion.archived": "Ended promotion",
  "promotion.restored": "Restored promotion",
  "package.created": "Added package",
  "package.archived": "Stopped selling package",
  "package.restored": "Sells package again",
  "sale.payment": "Recorded a later payment",
  "sale.written_off": "Wrote off money owed",
  "sale.refunded": "Recorded a refund",
  "review.hidden": "Hid a review",
  "review.shown": "Showed a review again",
  "service.archived": "Archived service",
  "service.restored": "Restored service",
  "staff.archived": "Archived team member",
  "staff.restored": "Restored team member",
  "time_off.added": "Added time off",
  "time_off.removed": "Removed time off",
  "salon.profile": "Changed salon profile",
  "gallery.added": "Added photo",
  "gallery.deleted": "Deleted photo",
  "content.changed": "Changed page text",
  "booking.status": "Changed booking",
  "account.password_changed": "Changed their password",
  "account.password_reset": "Reset their password",
  "account.invitation_accepted": "Chose a password with an invitation",
  "account.signed_out_everywhere": "Signed out everywhere",
  "account.two_step_on": "Turned on two-step sign-in",
  "account.two_step_off": "Turned off two-step sign-in",
  "account.two_step_reset": "Two-step sign-in was reset",
  "account.recovery_code_used": "Used a recovery code",
};

export default function PlatformActivityPage() {
  const [entries, setEntries] = useState<Entry[] | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loadingMore, setLoadingMore] = useState(false);

  const load = useCallback(async (before?: number) => {
    setError(null);
    try {
      const page = await platformFetch<Entry[]>(`/admin/audit?limit=${PAGE_SIZE}${before ? `&before=${before}` : ""}`);
      setEntries((shown) => (before && shown ? [...shown, ...page] : page));
      setHasMore(page.length === PAGE_SIZE);
    } catch (err) {
      setError(err instanceof PlatformApiError ? err.message : "Couldn't load the activity. Check your connection and try again.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function loadMore() {
    setLoadingMore(true);
    await load(entries?.at(-1)?.id);
    setLoadingMore(false);
  }

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Marketplace" title="Activity" description="What salon owners and operators have changed, newest first. Entries can't be edited or removed here." />
      {error && <ErrorState message={error} onRetry={() => (entries ? loadMore() : load())} />}
      {!entries && !error && <Skeleton className="h-80 rounded-lg" />}
      {entries?.length === 0 && <EmptyState icon={History} title="Nothing yet" description="Changes will appear here as people make them." />}
      {entries && entries.length > 0 && (
        <ol className="divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs">
          {entries.map((entry) => (
            <li key={entry.id} className="grid gap-1 px-4 py-3.5 text-sm sm:grid-cols-[150px_1fr] sm:px-5">
              <time dateTime={entry.at} className="text-taupe">{formatWhen(entry.at)}</time>
              <div className="min-w-0">
                <p className="break-words text-ink">
                  <span className="font-medium">{ACTION_LABEL[entry.action] ?? entry.action}</span>
                  {entry.target && ` · ${entry.target}`}
                </p>
                {Object.entries(entry.changes).map(([field, [before, after]]) => (
                  <p key={field} className="break-words text-taupe">{field.replaceAll("_", " ")}: {before || "none"} → {after || "none"}</p>
                ))}
                <p className="mt-0.5 break-words text-xs text-taupe">
                  {entry.actor_role === "client" ? "The client" : entry.actor_role === "command" ? `${entry.actor_email} (command on the server)` : `${entry.actor_email || "Deleted sign-in"} (${entry.actor_role === "platform_admin" ? "operator" : "salon"})`}{entry.salon_name && `, ${entry.salon_name}`}
                </p>
              </div>
            </li>
          ))}
        </ol>
      )}
      {hasMore && <Button variant="secondary" loading={loadingMore} onClick={loadMore}>Show older</Button>}
    </div>
  );
}
