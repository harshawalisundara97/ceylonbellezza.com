"use client";

import { useCallback, useEffect, useState } from "react";
import { Check, Eye } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { PageHeader } from "@/components/ui/PageHeading";
import Button from "@/components/ui/Button";
import Textarea from "@/components/ui/Textarea";
import Skeleton from "@/components/ui/Skeleton";
import ErrorState from "@/components/ui/ErrorState";
import Badge from "@/components/ui/Badge";
import { useToast } from "@/components/ui/Toast";
import { useAdminSalon } from "@/components/admin/AdminSalonContext";

interface ContentBlock {
  id: string;
  key: string;
  value: string;
}

const FIELDS = [
  {
    key: "about_us",
    label: "About your salon",
    help: "Your story, specialities and what makes a visit special. Two or three short paragraphs work best.",
    placeholder: "Founded in 2015, we're a family-run salon on Galle Road specialising in…",
    rows: 7,
  },
  {
    key: "contact_info",
    label: "Contact details",
    help: "Phone, WhatsApp, email and opening hours. Each item on its own line.",
    placeholder: "Phone: +94 11 …\nOpen Monday–Saturday, 9am–7pm",
    rows: 5,
  },
] as const;

type Key = (typeof FIELDS)[number]["key"];

export default function ContentPage() {
  const { salon } = useAdminSalon();
  const [values, setValues] = useState<Record<Key, string>>({ about_us: "", contact_info: "" });
  const [saved, setSaved] = useState<Record<Key, string>>({ about_us: "", contact_info: "" });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savingKey, setSavingKey] = useState<Key | null>(null);
  const { showToast } = useToast();

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const blocks = await adminFetch<ContentBlock[]>("/dashboard/content");
      const next: Record<Key, string> = { about_us: "", contact_info: "" };
      for (const block of blocks) {
        if (block.key === "about_us" || block.key === "contact_info") next[block.key] = block.value;
      }
      setValues(next);
      setSaved(next);
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Couldn't load your page content. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  async function handleSave(key: Key) {
    setSavingKey(key);
    try {
      await adminFetch<ContentBlock>(`/dashboard/content/${key}`, {
        method: "PUT",
        body: JSON.stringify({ value: values[key] }),
      });
      setSaved((prev) => ({ ...prev, [key]: values[key] }));
      showToast(key === "about_us" ? "About section saved" : "Contact details saved", "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't save. Try again.", "error");
    } finally {
      setSavingKey(null);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Your salon"
        title="Page content"
        description="The words on your public salon page. Changes go live as soon as you save."
      />

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : loading ? (
        <div className="grid gap-6 xl:grid-cols-2">
          <Skeleton className="h-96 rounded-lg" />
          <Skeleton className="h-96 rounded-lg" />
        </div>
      ) : (
        <div className="grid items-start gap-6 xl:grid-cols-[1fr_1fr]">
          <div className="space-y-4">
            {FIELDS.map((field) => {
              const dirty = values[field.key] !== saved[field.key];
              return (
                <section key={field.key} className="overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
                  <div className="flex items-start justify-between gap-3 px-5 pt-5">
                    <div>
                      <label htmlFor={field.key} className="text-[15px] font-semibold text-ink">{field.label}</label>
                      <p className="mt-0.5 text-[13px] text-taupe">{field.help}</p>
                    </div>
                    {dirty ? <Badge variant="warning" dot>Unsaved</Badge> : saved[field.key] ? <Badge variant="success" dot>Live</Badge> : <Badge variant="neutral">Empty</Badge>}
                  </div>
                  <div className="px-5 py-4">
                    <Textarea
                      id={field.key}
                      rows={field.rows}
                      value={values[field.key]}
                      placeholder={field.placeholder}
                      onChange={(e) => setValues({ ...values, [field.key]: e.target.value })}
                    />
                  </div>
                  <div className="flex items-center justify-between gap-3 border-t border-hairline bg-surface/50 px-5 py-3">
                    <span className="font-mono text-xs text-taupe">{values[field.key].length} characters</span>
                    <div className="flex gap-2">
                      {dirty && (
                        <Button variant="ghost" size="sm" onClick={() => setValues({ ...values, [field.key]: saved[field.key] })}>
                          Discard
                        </Button>
                      )}
                      <Button size="sm" onClick={() => handleSave(field.key)} loading={savingKey === field.key} disabled={!dirty}>
                        {!dirty && saved[field.key] ? <><Check className="h-3.5 w-3.5" aria-hidden /> Saved</> : "Save"}
                      </Button>
                    </div>
                  </div>
                </section>
              );
            })}
          </div>

          {/* Live preview */}
          <aside aria-label="Preview" className="xl:sticky xl:top-20">
            <p className="mb-2 flex items-center gap-1.5 text-[13px] font-medium text-taupe">
              <Eye className="h-4 w-4" aria-hidden /> Preview, as clients see it
            </p>
            <div className="overflow-hidden rounded-lg border border-line/80 bg-bg shadow-sm">
              <div className="flex items-center gap-1.5 border-b border-line/70 bg-surface px-4 py-2.5" aria-hidden>
                <span className="h-2.5 w-2.5 rounded-full bg-line" />
                <span className="h-2.5 w-2.5 rounded-full bg-line" />
                <span className="h-2.5 w-2.5 rounded-full bg-line" />
                <span className="ml-3 truncate font-mono text-[11px] text-taupe">ceylonbellezza.com/salons/{salon?.slug ?? "your-salon"}</span>
              </div>
              <div className="space-y-4 p-5">
                <div className="rounded-lg border border-line/70 bg-card p-6">
                  <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-champagne-dark">About</p>
                  <h2 className="mt-1 font-serif text-2xl font-semibold text-ink">{salon?.name ?? "Your salon"}</h2>
                  <p className="mt-3 whitespace-pre-line text-[15px] leading-relaxed text-taupe">
                    {values.about_us || <span className="italic text-taupe/60">Your About text will appear here.</span>}
                  </p>
                </div>
                <div className="rounded-lg border border-line/70 bg-card p-6">
                  <p className="text-2xs font-semibold uppercase tracking-[0.16em] text-champagne-dark">Contact</p>
                  <p className="mt-2 whitespace-pre-line text-[15px] leading-relaxed text-ink">
                    {values.contact_info || <span className="italic text-taupe/60">Your contact details will appear here.</span>}
                  </p>
                </div>
              </div>
            </div>
          </aside>
        </div>
      )}
    </div>
  );
}
