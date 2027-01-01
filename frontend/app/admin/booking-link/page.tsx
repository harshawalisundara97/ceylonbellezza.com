"use client";

import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { Copy, Download, Printer } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { useAdminSalon } from "@/components/admin/AdminSalonContext";
import Poster from "@/components/admin/Poster";
import Button, { buttonClasses } from "@/components/ui/Button";
import ErrorState from "@/components/ui/ErrorState";
import { PageHeader } from "@/components/ui/PageHeading";
import Skeleton from "@/components/ui/Skeleton";
import { useToast } from "@/components/ui/Toast";

interface Kit {
  works: boolean;
  links: { source: "poster" | "facebook" | "instagram" | "whatsapp"; address: string; opened: number }[];
  code_svg: string;
  code_png: string;
}

const PLACES = {
  poster: { name: "Poster and QR code", how: "What the code below opens." },
  facebook: { name: "Facebook", how: "For your page's button or a post." },
  instagram: { name: "Instagram", how: "For the link in your profile." },
  whatsapp: { name: "WhatsApp", how: "For your business profile, or a message to a client." },
};

export default function BookingLinkPage() {
  const { salon } = useAdminSalon();
  const { showToast } = useToast();
  const [kit, setKit] = useState<Kit | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      setKit(await adminFetch<Kit>("/dashboard/booking-link"));
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Couldn't load your links. Check your connection and try again.");
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function copy(address: string) {
    try {
      await navigator.clipboard.writeText(address);
      showToast("Link copied", "success");
    } catch {
      showToast("Couldn't copy. Select the link and copy it yourself.", "error");
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Your salon" title="Booking link" description="Bring clients straight to your booking page, from your wall or your pages elsewhere." />
      {error && <ErrorState message={error} onRetry={load} />}
      {!error && (!kit || !salon) && <Skeleton className="h-[420px] rounded-lg" />}
      {!error && kit && salon && (
        <>
          {!kit.works && (
            <p className="rounded-md border border-line bg-surface px-4 py-3 text-sm text-ink">
              Online booking is switched off for your salon, so clients who open these links can&rsquo;t book yet.
            </p>
          )}
          <div className="grid items-start gap-4 lg:grid-cols-[1fr_320px]">
            <section className="rounded-lg border border-line/80 bg-card shadow-xs" aria-labelledby="links-title">
              <div className="border-b border-hairline p-5">
                <h2 id="links-title" className="text-[15px] font-semibold text-ink">Your links</h2>
                <p className="mt-1 text-sm text-taupe">Use the one for each place, and you&rsquo;ll see which brings people. Nothing is kept about who opens them.</p>
              </div>
              <ul className="divide-y divide-hairline">
                {kit.links.map((link) => (
                  <li key={link.source} className="flex flex-wrap items-center gap-x-4 gap-y-2 p-5">
                    <div className="min-w-0 flex-1 basis-64">
                      <p className="text-sm font-semibold text-ink">{PLACES[link.source].name}</p>
                      <p className="text-xs text-taupe">{PLACES[link.source].how}</p>
                      <p className="mt-1 select-all break-all font-mono text-[13px] text-ink">{link.address}</p>
                    </div>
                    <p className="text-sm text-taupe">
                      <span className="font-semibold tabular-nums text-ink">{link.opened.toLocaleString("en")}</span> opened in 30 days
                    </p>
                    <Button variant="secondary" size="sm" onClick={() => copy(link.address)} aria-label={`Copy the link for ${PLACES[link.source].name}`}>
                      <Copy className="h-3.5 w-3.5" aria-hidden /> Copy
                    </Button>
                  </li>
                ))}
              </ul>
            </section>
            <section className="rounded-lg border border-line/80 bg-card p-5 shadow-xs" aria-labelledby="poster-title">
              <h2 id="poster-title" className="text-[15px] font-semibold text-ink">Poster and QR code</h2>
              <p className="mt-1 text-sm text-taupe">Clients point their phone&rsquo;s camera at it. Try it with your own phone before you hang it up.</p>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={kit.code_svg} alt={`QR code that opens ${kit.links[0].address}`} className="mx-auto my-5 h-52 w-52 rounded-sm border border-line" />
              <div className="flex flex-wrap gap-2">
                <Button onClick={() => window.print()}><Printer className="h-4 w-4" aria-hidden /> Print poster</Button>
                <a href={kit.code_png} download={`${salon.slug}-qr-code.png`} className={buttonClasses("secondary")}>
                  <Download className="h-4 w-4" aria-hidden /> Download code
                </a>
              </div>
            </section>
          </div>
          {createPortal(<div className="print-only print-poster"><Poster salon={salon} code={kit.code_svg} address={kit.links[0].address} /></div>, document.body)}
        </>
      )}
    </div>
  );
}
