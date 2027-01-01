"use client";

import { useState } from "react";
import { adminFetch } from "@/lib/adminApi";
import { saveFile } from "@/lib/saveFile";
import Button from "@/components/ui/Button";
import Modal from "@/components/ui/Modal";
import { useToast } from "@/components/ui/Toast";

const KINDS = {
  clients: {
    title: "Bring clients from a spreadsheet",
    one: "client",
    columns: "Name and Phone are needed. Email and Notes can be added.",
    example: "Name,Phone,Email,Notes\r\nNimali Perera,077 123 4567,nimali@example.com,Prefers mornings\r\n",
    note: "Nobody is written to. Having someone in this list doesn't mean they agreed to marketing messages.",
  },
  services: {
    title: "Bring services from a spreadsheet",
    one: "service",
    columns: "Name, Category, Price and Minutes are needed. Description can be added.",
    example: "Name,Category,Price,Minutes,Description\r\nHaircut,Hair,1500,45,Wash and cut\r\n",
    note: "They can be booked as soon as they are saved, and everyone on your team is set to do them.",
  },
};

interface ImportResult {
  new: number;
  known: number;
  problems: { row: number; column: string; message: string }[];
  problem_count: number;
  ignored_columns: string[];
  saved: boolean;
}

const MOST_BYTES = 2_000_000;

async function readText(file: File): Promise<string> {
  if (file.size > MOST_BYTES) throw new Error("This file is too big. Split it into smaller files.");
  const bytes = new Uint8Array(await file.arrayBuffer());
  if (bytes[0] === 0x50 && bytes[1] === 0x4b) throw new Error("This is an Excel file. In Excel, choose Save As and then “CSV UTF-8”, and use that file.");
  const wide = bytes[0] === 0xff && bytes[1] === 0xfe; // Excel's "Unicode text"
  try {
    return new TextDecoder(wide ? "utf-16le" : "utf-8", { fatal: true }).decode(bytes);
  } catch {
    throw new Error("The letters in this file can't be read. Save it as “CSV UTF-8” and try again.");
  }
}

/** Checks a file, shows what is wrong by row, and saves it only when nothing is. */
export default function ImportModal({ kind, onClose, onSaved }: { kind: keyof typeof KINDS; onClose: () => void; onSaved: () => void }) {
  const about = KINDS[kind];
  const { showToast } = useToast();
  const [text, setText] = useState("");
  const [fileName, setFileName] = useState("");
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const many = (count: number) => `${count.toLocaleString("en")} ${count === 1 ? about.one : `${about.one}s`}`;
  const send = (content: string, save: boolean) =>
    adminFetch<ImportResult>(`/dashboard/import/${kind}`, { method: "POST", body: JSON.stringify({ text: content, save }) });

  async function attempt(work: () => Promise<void>) {
    setBusy(true);
    setError(null);
    try {
      await work();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const choose = (file: File | undefined) =>
    file &&
    attempt(async () => {
      setResult(null);
      setFileName(file.name);
      const content = await readText(file);
      setText(content);
      setResult(await send(content, false));
    });

  const save = () =>
    attempt(async () => {
      const answer = await send(text, true);
      if (!answer.saved) return setResult(answer); // something changed since it was checked
      showToast(`${many(answer.new)} added`, "success");
      onSaved();
    });

  const ready = result !== null && result.problem_count === 0 && result.new > 0;

  return (
    <Modal
      open
      onClose={onClose}
      title={about.title}
      description={about.columns}
      size="lg"
      footer={
        <>
          <Button variant="secondary" onClick={onClose} disabled={busy}>Cancel</Button>
          <Button onClick={save} loading={busy && ready} disabled={!ready || busy}>{ready ? `Add ${many(result.new)}` : "Add"}</Button>
        </>
      }
    >
      <div className="space-y-4 text-sm text-ink">
        <p className="text-taupe">
          Save your spreadsheet as CSV, with the column names in the first row, and choose it here. It is checked first, and nothing is saved until you say so.{" "}
          <button type="button" className="font-medium text-accent underline underline-offset-2" onClick={() => saveFile(new Blob(["\ufeff", about.example], { type: "text/csv" }), `${kind}-example.csv`)}>
            Download an example
          </button>
        </p>
        <div>
          <label htmlFor="import-file" className="mb-1.5 block text-[13px] font-medium">CSV file</label>
          <input
            id="import-file"
            type="file"
            accept=".csv,.txt,text/csv"
            disabled={busy}
            className="block w-full text-sm text-transparent file:mr-3 file:rounded-sm file:border file:border-solid file:border-line file:bg-card file:px-3 file:py-2 file:text-sm file:font-medium file:text-ink"
            onChange={(e) => {
              choose(e.target.files?.[0]);
              e.target.value = ""; // so the same file can be chosen again once corrected
            }}
          />
          {fileName && <p className="mt-1.5 break-all text-taupe">{fileName}</p>}
        </div>
        {error && <p role="alert" className="rounded-sm border border-danger/20 bg-danger-light px-3.5 py-2.5 text-danger">{error}</p>}
        <div aria-live="polite" className="space-y-3">
          {busy && !result && <p className="text-taupe">Checking…</p>}
          {result && (
            <>
              <p className="font-medium">
                {result.problem_count > 0
                  ? `${result.problem_count.toLocaleString("en")} ${result.problem_count === 1 ? "thing" : "things"} to correct. Nothing has been saved.`
                  : result.new > 0 ? `${many(result.new)} to add.` : "Everything in this file is there already."}
              </p>
              {result.known > 0 && result.new > 0 && <p className="text-taupe">{many(result.known)} you have already, or repeated in the file, will be left as they are.</p>}
              {result.ignored_columns.length > 0 && <p className="text-taupe">Columns left out: {result.ignored_columns.join(", ")}.</p>}
            </>
          )}
        </div>
        {result && result.problems.length > 0 && (
          <div className="max-h-64 overflow-y-auto rounded-sm border border-line/80" tabIndex={0} role="region" aria-label="Rows to correct">
            <table className="w-full text-left">
              <thead className="sticky top-0 bg-surface text-xs text-taupe">
                <tr><th scope="col" className="px-3 py-2 font-medium">Row</th><th scope="col" className="px-3 py-2 font-medium">Column</th><th scope="col" className="px-3 py-2 font-medium">What is wrong</th></tr>
              </thead>
              <tbody className="divide-y divide-hairline">
                {result.problems.map((p, n) => (
                  <tr key={n}><td className="px-3 py-2 tabular-nums">{p.row}</td><td className="px-3 py-2">{p.column}</td><td className="px-3 py-2">{p.message}</td></tr>
                ))}
              </tbody>
            </table>
            {result.problem_count > result.problems.length && <p className="border-t border-hairline px-3 py-2 text-taupe">These are the first {result.problems.length}.</p>}
          </div>
        )}
        <p className="text-xs text-taupe">{about.note}</p>
      </div>
    </Modal>
  );
}
