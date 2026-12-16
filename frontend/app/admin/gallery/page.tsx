"use client";

import { useCallback, useEffect, useState } from "react";
import { Images, Plus, Trash2, Maximize2 } from "lucide-react";
import { adminFetch, AdminApiError } from "@/lib/adminApi";
import { PageHeader } from "@/components/ui/PageHeading";
import Button from "@/components/ui/Button";
import Input from "@/components/ui/Input";
import Field from "@/components/ui/Field";
import Modal from "@/components/ui/Modal";
import ConfirmDialog from "@/components/ui/ConfirmDialog";
import SmartImage from "@/components/ui/SmartImage";
import Skeleton from "@/components/ui/Skeleton";
import EmptyState from "@/components/ui/EmptyState";
import ErrorState from "@/components/ui/ErrorState";
import { useToast } from "@/components/ui/Toast";

interface GalleryItem {
  id: string;
  image_url: string;
  caption: string;
}

const EMPTY_FORM = { image_url: "", caption: "" };

export default function GalleryPage() {
  const [items, setItems] = useState<GalleryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [formOpen, setFormOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState<GalleryItem | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const [preview, setPreview] = useState<GalleryItem | null>(null);
  const { showToast } = useToast();

  const loadItems = useCallback(async () => {
    setItems(await adminFetch<GalleryItem[]>("/dashboard/gallery"));
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      await loadItems();
    } catch (err) {
      setError(err instanceof AdminApiError ? err.message : "Couldn't load your gallery. Check your connection and try again.");
    } finally {
      setLoading(false);
    }
  }, [loadItems]);

  useEffect(() => {
    load();
  }, [load]);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSaving(true);
    try {
      await adminFetch<GalleryItem>("/dashboard/gallery", {
        method: "POST",
        body: JSON.stringify({ image_url: form.image_url.trim(), caption: form.caption.trim() }),
      });
      setForm(EMPTY_FORM);
      setFormOpen(false);
      await loadItems();
      showToast("Photo added to your gallery", "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't add the photo. Try again.", "error");
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete() {
    if (!deleting) return;
    setDeleteBusy(true);
    try {
      await adminFetch<void>(`/dashboard/gallery/${deleting.id}`, { method: "DELETE" });
      setDeleting(null);
      setPreview(null);
      await loadItems();
      showToast("Photo removed from your gallery", "success");
    } catch (err) {
      showToast(err instanceof AdminApiError ? err.message : "Couldn't remove the photo. Try again.", "error");
    } finally {
      setDeleteBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Your salon"
        title="Gallery"
        description={items.length ? `${items.length} ${items.length === 1 ? "photo" : "photos"} on your public page, in this order.` : "Photos of your work and your space, shown on your public page."}
        actions={<Button onClick={() => setFormOpen(true)}><Plus className="h-4 w-4" aria-hidden /> Add photo</Button>}
      />

      {error ? (
        <ErrorState message={error} onRetry={load} />
      ) : loading ? (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="aspect-[4/5] rounded-lg" />
          ))}
        </div>
      ) : items.length === 0 ? (
        <EmptyState
          icon={Images}
          title="Show clients your work"
          description="Salons with photos get more bookings. Add pictures of finished looks, your chairs and your space."
          action={<Button onClick={() => setFormOpen(true)}><Plus className="h-4 w-4" aria-hidden /> Add your first photo</Button>}
        />
      ) : (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 xl:grid-cols-4">
          {items.map((item) => (
            <figure key={item.id} className="group relative overflow-hidden rounded-lg border border-line/80 bg-card shadow-xs">
              <button type="button" onClick={() => setPreview(item)} className="block w-full" aria-label={`Open ${item.caption || "photo"}`}>
                <SmartImage src={item.image_url} alt={item.caption || "Gallery photo"} className="aspect-[4/5] w-full" imgClassName="transition-transform duration-500 group-hover:scale-[1.03]" />
                <span className="absolute right-2.5 top-2.5 flex h-8 w-8 items-center justify-center rounded-full bg-card/90 text-ink opacity-0 shadow-sm transition-opacity group-hover:opacity-100">
                  <Maximize2 className="h-3.5 w-3.5" aria-hidden />
                </span>
              </button>
              <figcaption className="flex items-center gap-2 px-3 py-2.5">
                <span className="min-w-0 flex-1 truncate text-[13px] text-ink">{item.caption || <span className="text-taupe">No caption</span>}</span>
                <Button variant="danger-ghost" size="sm" className="h-7 w-7 px-0" onClick={() => setDeleting(item)} aria-label={`Remove ${item.caption || "photo"}`}>
                  <Trash2 className="h-3.5 w-3.5" aria-hidden />
                </Button>
              </figcaption>
            </figure>
          ))}
        </div>
      )}

      <Modal
        open={formOpen}
        onClose={() => setFormOpen(false)}
        title="Add photo"
        description="Paste a link to an image you own or have the rights to use."
        footer={
          <>
            <Button variant="secondary" onClick={() => setFormOpen(false)} disabled={saving}>Cancel</Button>
            <Button type="submit" form="gallery-form" loading={saving} disabled={!form.image_url.trim()}>Add photo</Button>
          </>
        }
      >
        <form id="gallery-form" onSubmit={handleSubmit} className="space-y-4">
          <SmartImage
            key={form.image_url}
            src={form.image_url.trim() || null}
            alt="Preview"
            fallbackLabel={form.image_url.trim() ? "Can't load this link" : "Preview appears here"}
            className="aspect-[16/10] w-full rounded-md"
          />
          <Field label="Image URL" htmlFor="gallery-url" hint="A direct link to a JPG, PNG or WebP image, or a path like /images/…">
            <Input id="gallery-url" required value={form.image_url} onChange={(e) => setForm({ ...form, image_url: e.target.value })} placeholder="https://…" />
          </Field>
          <Field label="Caption" htmlFor="gallery-caption" optional>
            <Input id="gallery-caption" value={form.caption} onChange={(e) => setForm({ ...form, caption: e.target.value })} placeholder="e.g. Balayage with soft curls" />
          </Field>
        </form>
      </Modal>

      <Modal open={preview !== null} onClose={() => setPreview(null)} size="lg" title={preview?.caption || "Photo"}
        footer={preview && (
          <>
            <Button variant="danger-ghost" className="sm:mr-auto" onClick={() => setDeleting(preview)}><Trash2 className="h-4 w-4" aria-hidden /> Remove</Button>
            <Button variant="secondary" onClick={() => setPreview(null)}>Close</Button>
          </>
        )}
      >
        {preview && <SmartImage src={preview.image_url} alt={preview.caption || "Gallery photo"} className="max-h-[65vh] w-full rounded-md" imgClassName="object-contain bg-surface" />}
      </Modal>

      <ConfirmDialog
        open={deleting !== null}
        title="Remove this photo?"
        description="It will no longer appear on your public salon page."
        confirmLabel="Remove photo"
        loading={deleteBusy}
        onConfirm={handleDelete}
        onCancel={() => setDeleting(null)}
      />
    </div>
  );
}
