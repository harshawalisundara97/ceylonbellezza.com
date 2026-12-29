"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { Check, Copy, Inbox, Mail, MessageSquareText, Phone, X } from "lucide-react";
import { platformFetch, PlatformApiError } from "@/lib/platformApi";
import { useToast } from "@/components/ui/Toast";
import { PageHeader } from "@/components/ui/PageHeading";
import Button from "@/components/ui/Button";
import Modal from "@/components/ui/Modal";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import Avatar from "@/components/ui/Avatar";
import StatusBadge from "@/components/ui/StatusBadge";
import Tabs from "@/components/ui/Tabs";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import SalonDetailsFields, { EMPTY_SALON_DETAILS, SalonDetails, salonDetailsPayload } from "@/components/platform/SalonDetailsFields";

interface Lead {
  id: string;
  contact_name: string;
  contact_phone: string;
  contact_email: string;
  message: string;
  status: string;
  created_at: string;
}

interface ApprovalResult {
  email: string;
  password: string;
  emailSent: boolean;
  salonName: string;
}

function timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime();
  const days = Math.floor(diff / 86_400_000);
  if (days <= 0) {
    const hours = Math.floor(diff / 3_600_000);
    return hours <= 0 ? "Just now" : `${hours}h ago`;
  }
  if (days === 1) return "Yesterday";
  if (days < 30) return `${days} days ago`;
  return new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
}

export default function PlatformLeadsPage() {
  const { showToast } = useToast();
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tab, setTab] = useState("pending");
  const [reviewing, setReviewing] = useState<Lead | null>(null);
  const [details, setDetails] = useState<SalonDetails>(EMPTY_SALON_DETAILS);
  const [slugTouched, setSlugTouched] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [rejecting, setRejecting] = useState<Lead | null>(null);
  const [rejectBusy, setRejectBusy] = useState(false);
  const [result, setResult] = useState<ApprovalResult | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setLeads(await platformFetch<Lead[]>("/admin/leads"));
    } catch (err) {
      setError(err instanceof PlatformApiError ? err.message : "Couldn't load partner requests. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const counts = useMemo(() => {
    const c: Record<string, number> = { pending: 0, approved: 0, rejected: 0 };
    for (const l of leads) c[l.status] = (c[l.status] ?? 0) + 1;
    return c;
  }, [leads]);

  const visible = useMemo(
    () => leads.filter((l) => l.status === tab).sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime()),
    [leads, tab]
  );

  function startReview(lead: Lead) {
    setReviewing(lead);
    setDetails(EMPTY_SALON_DETAILS);
    setSlugTouched(false);
  }

  async function handleReject() {
    if (!rejecting) return;
    setRejectBusy(true);
    try {
      const updated = await platformFetch<Lead>(`/admin/leads/${rejecting.id}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status: "rejected" }),
      });
      setLeads((prev) => prev.map((l) => (l.id === updated.id ? updated : l)));
      showToast(`Request from ${rejecting.contact_name} declined`, "success");
      setRejecting(null);
    } catch (err) {
      showToast(err instanceof PlatformApiError ? err.message : "Couldn't decline the request. Try again.", "error");
    } finally {
      setRejectBusy(false);
    }
  }

  async function handleApprove(event: React.FormEvent) {
    event.preventDefault();
    if (!reviewing) return;
    setSubmitting(true);
    try {
      const response = await platformFetch<{ email_sent: boolean; temporary_password: string }>(`/admin/leads/${reviewing.id}/approve`, {
        method: "POST",
        body: JSON.stringify(salonDetailsPayload(details)),
      });
      setResult({ email: reviewing.contact_email, password: response.temporary_password, emailSent: response.email_sent, salonName: details.name });
      setReviewing(null);
      await load();
      showToast(`${details.name} created`, "success");
    } catch (err) {
      showToast(err instanceof PlatformApiError ? err.message : "Couldn't approve the request. Try again.", "error");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Marketplace"
        title="Partner requests"
        description="Salon owners who asked to join through the For business page. Approving one creates the salon and its owner's sign-in."
      />

      <Tabs
        tabs={[
          { key: "pending", label: "Waiting for review", count: counts.pending },
          { key: "approved", label: "Approved", count: counts.approved },
          { key: "rejected", label: "Declined", count: counts.rejected },
        ]}
        activeKey={tab}
        onChange={setTab}
      />

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : loading ? (
        <div className="space-y-3">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-32 rounded-lg" />)}
        </div>
      ) : visible.length === 0 ? (
        <EmptyState
          icon={Inbox}
          title={tab === "pending" ? "No requests waiting" : tab === "approved" ? "Nothing approved yet" : "Nothing declined"}
          description={tab === "pending" ? "New requests from the For business page will appear here." : undefined}
        />
      ) : (
        <ul className="grid gap-4 lg:grid-cols-2">
          {visible.map((lead) => (
            <li key={lead.id} className="flex flex-col rounded-lg border border-line/80 bg-card shadow-xs">
              <div className="flex items-start gap-4 p-5">
                <Avatar name={lead.contact_name} size="lg" />
                <div className="min-w-0 flex-1">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="truncate font-serif text-2xl font-semibold leading-tight text-ink">{lead.contact_name}</p>
                      <p className="text-xs text-taupe">Received {timeAgo(lead.created_at)}</p>
                    </div>
                    <StatusBadge status={lead.status} />
                  </div>
                  <div className="mt-3 flex flex-wrap gap-x-5 gap-y-1 text-[13px] text-ink">
                    <a href={`tel:${lead.contact_phone.replace(/\s+/g, "")}`} className="inline-flex items-center gap-1.5 hover:text-accent">
                      <Phone className="h-3.5 w-3.5 text-taupe" aria-hidden /> <span className="font-mono">{lead.contact_phone}</span>
                    </a>
                    <a href={`mailto:${lead.contact_email}`} className="inline-flex min-w-0 items-center gap-1.5 hover:text-accent">
                      <Mail className="h-3.5 w-3.5 shrink-0 text-taupe" aria-hidden /> <span className="truncate">{lead.contact_email}</span>
                    </a>
                  </div>
                </div>
              </div>
              {lead.message && (
                <blockquote className="mx-5 mb-5 flex gap-2.5 rounded-md bg-surface/70 p-3.5 text-sm leading-relaxed text-ink">
                  <MessageSquareText className="mt-0.5 h-4 w-4 shrink-0 text-champagne-dark" aria-hidden />
                  <span>{lead.message}</span>
                </blockquote>
              )}
              {lead.status === "pending" && (
                <div className="mt-auto flex justify-end gap-2 border-t border-hairline px-5 py-3">
                  <Button variant="danger-ghost" size="sm" onClick={() => setRejecting(lead)}>
                    <X className="h-3.5 w-3.5" aria-hidden /> Decline
                  </Button>
                  <Button size="sm" onClick={() => startReview(lead)}>
                    <Check className="h-3.5 w-3.5" aria-hidden /> Review &amp; approve
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ul>
      )}

      <Modal
        open={reviewing !== null}
        onClose={() => setReviewing(null)}
        size="lg"
        title="Approve and create salon"
        description={reviewing ? `Set up the listing for ${reviewing.contact_name}. They'll become the salon's owner.` : undefined}
        footer={
          <>
            <Button variant="secondary" onClick={() => setReviewing(null)} disabled={submitting}>Cancel</Button>
            <Button type="submit" form="approve-form" loading={submitting}>Approve &amp; create salon</Button>
          </>
        }
      >
        {reviewing && (
          <form id="approve-form" onSubmit={handleApprove} className="space-y-5">
            {reviewing.message && (
              <p className="rounded-md bg-surface/70 p-3.5 text-[13px] leading-relaxed text-taupe">
                <span className="font-medium text-ink">Their message: </span>
                {reviewing.message}
              </p>
            )}
            <SalonDetailsFields value={details} onChange={setDetails} slugTouched={slugTouched} onSlugTouched={() => setSlugTouched(true)} idPrefix="approve" />
            <p className="text-xs text-taupe">
              The owner&rsquo;s sign-in uses <span className="font-medium text-ink">{reviewing.contact_email}</span> with a temporary password, which is emailed to them when email is configured.
            </p>
          </form>
        )}
      </Modal>

      <Modal
        open={result !== null}
        onClose={() => setResult(null)}
        title={result ? `${result.salonName} is live` : ""}
        footer={<Button onClick={() => setResult(null)}>Done</Button>}
      >
        {result && (
          <div className="space-y-4 text-sm">
            {result.emailSent ? (
              <p className="text-ink">We emailed sign-in details to <strong>{result.email}</strong>.</p>
            ) : (
              <>
                <p className="text-ink">
                  The invitation email couldn&rsquo;t be sent. Share these sign-in details with the owner yourself. The password is shown only once.
                </p>
                <dl className="divide-y divide-hairline rounded-md border border-line/70">
                  <div className="flex items-center justify-between gap-3 px-4 py-3">
                    <dt className="text-taupe">Email</dt>
                    <dd className="font-medium text-ink">{result.email}</dd>
                  </div>
                  <div className="flex items-center justify-between gap-3 px-4 py-3">
                    <dt className="text-taupe">Temporary password</dt>
                    <dd className="flex items-center gap-2">
                      <code className="rounded-sm bg-surface px-2 py-1 font-mono text-[13px] text-ink">{result.password}</code>
                      <Button
                        variant="ghost"
                        size="sm"
                        aria-label="Copy password"
                        onClick={() =>
                          navigator.clipboard
                            ?.writeText(result.password)
                            .then(() => showToast("Password copied", "success"))
                            .catch(() => showToast("Couldn't copy. Select the password and copy it manually.", "error"))
                        }
                      >
                        <Copy className="h-3.5 w-3.5" aria-hidden />
                      </Button>
                    </dd>
                  </div>
                  <div className="flex items-center justify-between gap-3 px-4 py-3">
                    <dt className="text-taupe">Sign in at</dt>
                    <dd className="font-mono text-[13px] text-ink">/admin/login</dd>
                  </div>
                </dl>
              </>
            )}
          </div>
        )}
      </Modal>

      <ConfirmDialog
        open={rejecting !== null}
        title={`Decline ${rejecting?.contact_name ?? "this request"}?`}
        description="The request moves to Declined. No salon or account is created and they aren't notified automatically."
        confirmLabel="Decline request"
        loading={rejectBusy}
        onConfirm={handleReject}
        onCancel={() => setRejecting(null)}
      />
    </div>
  );
}
