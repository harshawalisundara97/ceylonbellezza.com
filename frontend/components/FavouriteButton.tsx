"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Heart } from "lucide-react";
import { ClientApiError, getFavourites, isSignedIn, setFavourite } from "@/lib/clientAccount";
import { cn } from "@/components/ui/cn";
import { useToast } from "@/components/ui/Toast";
import { useT } from "@/lib/i18n/client";

export default function FavouriteButton({ slug }: { slug: string }) {
  const t = useT();
  const router = useRouter();
  const { showToast } = useToast();
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!isSignedIn()) return;
    let current = true;
    getFavourites()
      .then((salons) => current && setSaved(salons.some((salon) => salon.slug === slug)))
      .catch(() => {}); // the salon page matters more than this button
    return () => {
      current = false;
    };
  }, [slug]);

  async function toggle() {
    if (!isSignedIn()) return router.push("/account");
    setBusy(true);
    try {
      await setFavourite(slug, !saved);
      setSaved(!saved);
      showToast(saved ? t("Removed from your favourites") : t("Saved to your favourites"), "success");
    } catch (err) {
      if (err instanceof ClientApiError && err.signedOut) return router.push("/account");
      showToast(err instanceof Error ? err.message : t("That didn't work. Try again."), "error");
    } finally {
      setBusy(false);
    }
  }

  return (
    <button
      type="button"
      onClick={toggle}
      disabled={busy}
      aria-pressed={saved}
      className="inline-flex h-12 items-center justify-center gap-2 rounded-pill border border-line bg-card px-5 text-[15px] font-medium text-ink shadow-xs transition-colors hover:border-accent/40 disabled:opacity-60"
    >
      <Heart className={cn("h-4 w-4", saved && "fill-current text-danger")} aria-hidden /> {t("Favourite")}
    </button>
  );
}
