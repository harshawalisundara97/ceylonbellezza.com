"use client";

import { useState } from "react";
import { getReviews } from "@/lib/api";
import { formatDate } from "@/lib/salonTime";
import { Review } from "@/lib/types";
import Button from "@/components/ui/Button";
import Stars from "@/components/ui/Stars";
import { useT } from "@/lib/i18n/client";

interface ReviewListProps {
  slug: string;
  rating: number;
  initial: { reviews: Review[]; total: number };
}

export default function ReviewList({ slug, rating, initial }: ReviewListProps) {
  const t = useT();
  const [reviews, setReviews] = useState(initial.reviews);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);

  async function loadMore() {
    setLoading(true);
    setFailed(false);
    try {
      const next = await getReviews(slug, reviews.length);
      // One written in the meantime moves the others along, so some can arrive twice.
      setReviews((shown) => [...shown, ...next.reviews.filter((r) => !shown.some((s) => s.id === r.id))]);
    } catch {
      setFailed(true);
    } finally {
      setLoading(false);
    }
  }

  return (
    <section id="reviews" className="scroll-mt-32 border-t border-line/70 py-10">
      <h2 className="font-serif text-[2.2rem] font-semibold leading-none text-ink">{t("Reviews")}</h2>
      <p className="mt-4 flex flex-wrap items-center gap-2 text-sm text-taupe">
        <Stars rating={rating} />
        <span>
          {t.rich(
            initial.total === 1
              ? "{rating} from {count} review, all by clients after a completed booking"
              : "{rating} from {count} reviews, all by clients after a completed booking",
            { rating: <span className="font-semibold text-ink">{rating.toFixed(1)}</span>, count: initial.total }
          )}
        </span>
      </p>
      <ul className="mt-5 divide-y divide-hairline">
        {reviews.map((review) => (
          <li key={review.id} className="py-4">
            <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm">
              <span className="font-semibold text-ink">{review.author}</span>
              <Stars rating={review.rating} />
              <span className="text-taupe">{review.service_name}, {t.date(review.created_at, { month: "long", year: "numeric" })}</span>
            </p>
            {review.comment && <p className="mt-1.5 whitespace-pre-line break-words text-[15px] leading-relaxed text-ink">{review.comment}</p>}
          </li>
        ))}
      </ul>
      {failed && <p role="alert" className="text-sm text-danger">{t("We couldn’t load more reviews. Please try again.")}</p>}
      {reviews.length < initial.total && <Button variant="secondary" className="mt-2" loading={loading} onClick={loadMore}>{t("Show more reviews")}</Button>}
    </section>
  );
}
