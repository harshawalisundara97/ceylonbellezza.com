"use client";

import { useEffect, useState } from "react";
import { ClientItem, fetchClients } from "@/lib/clientRecords";
import Field from "@/components/ui/Field";
import Input from "@/components/ui/Input";

/** Finds one of the salon's clients by name, phone or email. */
export default function ClientPicker({ value, onChange }: { value: ClientItem | null; onChange: (client: ClientItem | null) => void }) {
  const [words, setWords] = useState("");
  const [found, setFound] = useState<ClientItem[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (words.trim().length < 2) return;
    let current = true;
    const wait = setTimeout(() => {
      fetchClients(words.trim(), "name", 0, 5)
        .then((list) => current && (setFound(list.clients), setFailed(false)))
        .catch(() => current && setFailed(true));
    }, 250);
    return () => {
      current = false;
      clearTimeout(wait);
    };
  }, [words]);

  if (value) {
    return (
      <p className="flex items-center justify-between gap-4 text-sm text-ink">
        <span className="min-w-0 break-words"><span className="font-medium">{value.name}</span> <span className="text-taupe">{value.phone}</span></span>
        <button type="button" className="shrink-0 text-accent underline underline-offset-4" onClick={() => onChange(null)}>Change client</button>
      </p>
    );
  }
  const shown = words.trim().length >= 2 ? found : null;
  return (
    <div className="space-y-2">
      <Field label="Which client" htmlFor="find-client" hint="Someone in your client list, by name or phone">
        <Input id="find-client" type="search" autoComplete="off" maxLength={100} value={words} onChange={(e) => setWords(e.target.value)} />
      </Field>
      {failed && <p className="text-sm text-danger" role="alert">Your clients couldn&rsquo;t be searched. Try again.</p>}
      {shown && (shown.length === 0 ? <p className="text-sm text-taupe" role="status">Nobody found.</p> : (
        <ul aria-label="Clients found" className="divide-y divide-hairline rounded-sm border border-line/80">
          {shown.map((client) => (
            <li key={client.id}>
              <button type="button" className="w-full px-3 py-2 text-left text-sm text-ink hover:bg-surface/50" onClick={() => onChange(client)}>
                {client.name} <span className="text-taupe">{client.phone}</span>
              </button>
            </li>
          ))}
        </ul>
      ))}
    </div>
  );
}
