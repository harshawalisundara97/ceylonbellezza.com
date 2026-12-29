"use client";

import { useEffect, useRef, useState } from "react";
import { usePathname } from "next/navigation";
import { MessageCircle, X, Send } from "lucide-react";
import { useT } from "@/lib/i18n/client";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export default function ChatWidget() {
  const t = useT();
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);

  const opener = useRef<HTMLButtonElement>(null);
  const closed = useRef(false);

  // The button is only there again after closing.
  useEffect(() => {
    if (!open && closed.current) opener.current?.focus();
  }, [open]);

  function close() {
    closed.current = true;
    setOpen(false);
  }

  const pathname = usePathname();
  if (pathname?.startsWith("/admin") || pathname?.startsWith("/platform")) {
    return null;
  }

  async function handleSend(event: React.FormEvent) {
    event.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || loading) return;

    const history = messages.slice(-10);
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setInput("");
    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: trimmed, history }),
      });
      const body = await response.json().catch(() => null);
      if (!response.ok) {
        const detail = typeof body?.detail === "string" ? body.detail : t("Sorry, something went wrong — try again.");
        setMessages((prev) => [...prev, { role: "assistant", content: detail }]);
        return;
      }
      setMessages((prev) => [...prev, { role: "assistant", content: body.reply }]);
    } catch {
      setMessages((prev) => [...prev, { role: "assistant", content: t("Sorry, something went wrong — try again.") }]);
    } finally {
      setLoading(false);
    }
  }

  const suggestions = [t("Which salons are in Kandy?"), t("Cheapest men's haircut?"), t("Do any salons do bridal makeup?")];

  if (!open) {
    return (
      <button
        type="button"
        onClick={() => setOpen(true)}
        className="fixed bottom-5 right-5 z-40 flex h-14 items-center gap-2 rounded-pill bg-forest pl-4 pr-5 text-sm font-medium text-white shadow-floating ring-1 ring-champagne/30 transition-transform hover:-translate-y-0.5 sm:bottom-6 sm:right-6"
        aria-label={t("Ask about salons")}
        ref={opener}
      >
        <MessageCircle className="h-5 w-5 text-champagne" aria-hidden />
        <span className="hidden sm:inline">{t("Ask about salons")}</span>
      </button>
    );
  }

  return (
    <div
      className="fixed inset-x-3 bottom-3 z-40 flex h-[min(520px,calc(100vh-1.5rem))] flex-col overflow-hidden rounded-xl border border-line/70 bg-card shadow-lg sm:inset-x-auto sm:bottom-6 sm:right-6 sm:w-[360px]"
      role="dialog"
      onKeyDown={(event) => event.key === "Escape" && close()}
      aria-label={t("Salon assistant")}
    >
      <div className="relative flex items-center justify-between bg-forest px-4 py-3.5">
        <span className="absolute inset-x-0 bottom-0 h-px bg-gradient-to-r from-transparent via-champagne/60 to-transparent" aria-hidden />
        <div>
          <p className="font-serif text-xl font-semibold leading-tight text-white">Ceylon <span className="italic text-champagne">Bellezza</span></p>
          <p className="text-xs text-white/60">{t("Ask about salons, services and prices")}</p>
        </div>
        <button type="button" onClick={close} aria-label={t("Close chat")} className="rounded-sm p-1.5 text-white/70 hover:bg-white/10 hover:text-white">
          <X className="h-5 w-5" />
        </button>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto p-4 scrollbar-thin" aria-live="polite">
        {messages.length === 0 && (
          <div>
            <p className="text-sm text-taupe">{t("Hi! I can help you find a salon. Try one of these:")}</p>
            <div className="mt-3 flex flex-col items-start gap-2">
              {suggestions.map((q) => (
                <button key={q} type="button" onClick={() => setInput(q)} className="rounded-pill border border-line px-3 py-1.5 text-left text-[13px] text-ink transition-colors hover:border-accent/40 hover:bg-surface">
                  {q}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map((message, index) => (
          <div
            key={index}
            className={`max-w-[85%] whitespace-pre-line rounded-lg px-3.5 py-2.5 text-sm leading-relaxed ${
              message.role === "user" ? "ml-auto rounded-br-sm bg-accent text-white" : "rounded-bl-sm bg-surface text-ink"
            }`}
          >
            {message.content}
          </div>
        ))}
        {loading && (
          <div className="flex w-fit gap-1 rounded-lg rounded-bl-sm bg-surface px-3.5 py-3">
            <span className="sr-only">{t("Assistant is typing")}</span>
            {[0, 1, 2].map((i) => (
              <span key={i} className="h-1.5 w-1.5 animate-bounce rounded-full bg-taupe/60" style={{ animationDelay: `${i * 120}ms` }} />
            ))}
          </div>
        )}
      </div>

      <form onSubmit={handleSend} className="flex items-center gap-2 border-t border-hairline p-3">
        <input
          type="text"
          autoFocus
          value={input}
          onChange={(event) => setInput(event.target.value)}
          placeholder={t("Ask a question…")}
          aria-label={t("Your question")}
          className="h-10 flex-1 rounded-pill border border-line bg-card px-4 text-sm text-ink placeholder:text-taupe focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/10"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="flex h-10 w-10 items-center justify-center rounded-full bg-accent text-white transition-colors hover:bg-accent/90 disabled:opacity-40"
          aria-label={t("Send message")}
        >
          <Send className="h-4 w-4" />
        </button>
      </form>
    </div>
  );
}
