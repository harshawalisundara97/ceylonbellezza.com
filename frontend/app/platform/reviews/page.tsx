"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { MessageSquareQuote } from "lucide-react";
import { platformFetch, PlatformApiError } from "@/lib/platformApi";
import { formatWhen } from "@/lib/salonTime";
import type { Review } from "@/lib/types";
import Badge from "@/components/ui/Badge";
import Button from "@/components/ui/Button";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import Stars from "@/components/ui/Stars";
import { useToast } from "@/components/ui/Toast";

interface ReviewForOperator extends Review {
  salon_name: string;
  salon_slug: string;
  booking_reference: string;
  hidden: boolean;
}

const PAGE_SIZE = 50;

export default function ReviewsPage() {
  const { showToast } = useToast();
  const [reviews, setReviews] = useState<ReviewForOperator[] | null>(null);
  const [hasMore, setHasMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async (skip: number) => {
    setError(null);
    try {
      const page = await platformFetch<ReviewForOperator[]>(`/admin/reviews?skip=${skip}&limit=${PAGE_SIZE}`);
      setReviews((shown) => [...(skip ? shown ?? [] : []), ...page.filter((r) => !skip || !shown?.some((s) => s.id === r.id))]);
      setHasMore(page.length === PAGE_SIZE);
    } catch (err) {
      setError(err instanceof PlatformApiError ? err.message : "Couldn't load reviews. Check your connection and try again.");
    }
  }, []);

  useEffect(() => {
    load(0);
  }, [load]);

  async function setHidden(review: ReviewForOperator, hidden: boolean) {
    setBusy(review.id);
    try {
      const saved = await platformFetch<ReviewForOperator>(`/admin/reviews/${review.id}`, { method: "PATCH", body: JSON.stringify({ hidden }) });
      setReviews((shown) => shown?.map((r) => (r.id === saved.id ? saved : r)) ?? null);
      showToast(hidden ? "Review hidden" : "Review is public again", "success");
    } catch (err) {
      showToast(err instanceof PlatformApiError ? err.message : "That didn't work. Try again.", "error");
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Trust" title="Reviews" description="Hide a review only if it is abusive, not because it is negative. Hidden reviews don't count towards the rating." />
      {error && <ErrorState message={error} onRetry={() => load(0)} />}
      {!reviews && !error && <Skeleton className="h-72 rounded-lg" />}
      {reviews?.length === 0 && <EmptyState icon={MessageSquareQuote} title="No reviews yet" description="Clients can write one after the salon marks their visit as completed." />}
      {reviews && reviews.length > 0 && (
        <ul className="divide-y divide-hairline rounded-lg border border-line/80 bg-card shadow-xs">
          {reviews.map((review) => (
            <li key={review.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-start">
              <div className="min-w-0 flex-1 text-sm">
                <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
                  <Link href={`/salons/${review.salon_slug}`} className="font-semibold text-ink hover:text-accent">{review.salon_name}</Link>
                  <Stars rating={review.rating} />
                  {review.hidden && <Badge variant="neutral">Hidden</Badge>}
                </p>
                {review.comment && <p className="mt-1.5 whitespace-pre-line break-words text-ink">{review.comment}</p>}
                <p className="mt-1.5 text-xs text-taupe">{review.author}, {review.service_name}, booking {review.booking_reference}, {formatWhen(review.created_at)}</p>
              </div>
              <Button variant="secondary" size="sm" loading={busy === review.id} onClick={() => setHidden(review, !review.hidden)}>
                {review.hidden ? "Show" : "Hide"}
              </Button>
            </li>
          ))}
        </ul>
      )}
      {hasMore && <Button variant="secondary" onClick={() => load(reviews?.length ?? 0)}>Show older</Button>}
    </div>
  );
}
