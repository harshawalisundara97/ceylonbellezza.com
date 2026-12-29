"use client";

import { FormEvent, useState } from "react";
import { Star } from "lucide-react";
import Button from "@/components/ui/Button";
import Field from "@/components/ui/Field";
import Textarea from "@/components/ui/Textarea";
import { cn } from "@/components/ui/cn";
import { useT } from "@/lib/i18n/client";
import { msg } from "@/lib/i18n/core";

const WORDS = [msg("Poor"), msg("Could be better"), msg("Fine"), msg("Good"), msg("Excellent")];

export default function ReviewForm({ salonName, busy, onSend }: { salonName: string; busy: boolean; onSend: (rating: number, comment: string) => void }) {
  const t = useT();
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState("");

  function send(event: FormEvent) {
    event.preventDefault();
    onSend(rating, comment);
  }

  return (
    <form onSubmit={send} className="mt-6 space-y-4 rounded-xl border border-line/80 bg-card p-5 shadow-sm sm:p-7">
      <h2 className="font-serif text-2xl font-semibold text-ink">{t("How was your visit?")}</h2>
      <fieldset>
        <legend className="text-[13px] font-medium text-ink">{t("Your rating")}</legend>
        <div className="mt-2 flex items-center gap-1">
          {WORDS.map((word, i) => (
            <label key={word} className="relative cursor-pointer rounded-sm p-1 text-champagne-dark focus-within:ring-2 focus-within:ring-accent">
              <input type="radio" name="rating" required value={i + 1} checked={rating === i + 1} onChange={() => setRating(i + 1)} className="absolute inset-0 cursor-pointer opacity-0" />
              <Star className={cn("h-7 w-7", i < rating ? "fill-current" : "opacity-50")} aria-hidden />
              <span className="sr-only">{t("{rating} out of 5", { rating: i + 1 })}, {t(word)}</span>
            </label>
          ))}
          {rating > 0 && <span className="ml-2 text-sm text-taupe" aria-hidden>{t(WORDS[rating - 1])}</span>}
        </div>
      </fieldset>
      <Field label={t("Your review")} htmlFor="review-comment" optional hint={t("Shown on {salon}'s page with your first name. You can't change it later.", { salon: salonName })}>
        <Textarea id="review-comment" rows={4} maxLength={1000} value={comment} onChange={(e) => setComment(e.target.value)} />
      </Field>
      <Button type="submit" loading={busy} disabled={rating === 0}>{t("Send review")}</Button>
    </form>
  );
}
