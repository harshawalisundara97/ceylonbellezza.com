"use client";

import { useEffect } from "react";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/** Tells the salon that one of its links was opened, and from where. Nothing about the visitor is sent. */
export default function CountOpening({ slug }: { slug: string }) {
  useEffect(() => {
    const url = new URL(window.location.href);
    const source = url.searchParams.get("from");
    if (!source) return;
    // Taken off, so reloading or passing the page on doesn't count again.
    url.searchParams.delete("from");
    window.history.replaceState(window.history.state, "", url);
    fetch(`${API_URL}/salons/${encodeURIComponent(slug)}/opens`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source }),
      keepalive: true,
    }).catch(() => undefined); // the visitor has come to book
  }, [slug]);

  return null;
}
