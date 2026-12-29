"use client";

import { useT } from "@/lib/i18n/client";

export default function SearchBar({ value, onChange }: { value: string; onChange: (value: string) => void }) {
  const t = useT();
  return (
    <input
      type="text"
      value={value}
      onChange={(event) => onChange(event.target.value)}
      placeholder={t("Search by salon name or city...")}
      className="w-full max-w-md rounded-full border border-hairline bg-white px-5 py-3 text-sm text-ink shadow-lg shadow-black/5 focus:border-accent focus:outline-none focus:ring-1 focus:ring-accent"
    />
  );
}
