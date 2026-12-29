"use client";

import { useEffect, useRef, ReactNode, useId } from "react";
import { createPortal } from "react-dom";
import { AnimatePresence, motion } from "framer-motion";
import { X } from "lucide-react";
import { modalOverlay, modalContent, usePrefersReducedMotion } from "@/lib/motion";
import { cn } from "./cn";
import { useT } from "@/lib/i18n/client";

interface ModalProps {
  open: boolean;
  onClose: () => void;
  children: ReactNode;
  title?: string;
  description?: string;
  footer?: ReactNode;
  size?: "sm" | "md" | "lg" | "xl";
}

const SIZE = { sm: "max-w-md", md: "max-w-lg", lg: "max-w-2xl", xl: "max-w-4xl" };

export default function Modal({ open, onClose, children, title, description, footer, size = "md" }: ModalProps) {
  const t = useT();
  const contentRef = useRef<HTMLDivElement>(null);
  const reducedMotion = usePrefersReducedMotion();
  const titleId = useId();

  const close = useRef(onClose);
  useEffect(() => {
    close.current = onClose;
  });

  useEffect(() => {
    if (!open) return;
    const previouslyFocused = document.activeElement as HTMLElement | null;
    const originalOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const focusTimer = window.setTimeout(() => {
      const first = contentRef.current?.querySelector<HTMLElement>(
        'input:not([disabled]), select, textarea, button:not([data-modal-close]):not([disabled])'
      );
      (first ?? contentRef.current)?.focus();
    }, 50);

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        close.current();
        return;
      }
      if (event.key !== "Tab" || !contentRef.current) return;
      const focusable = contentRef.current.querySelectorAll<HTMLElement>(
        'a[href], button:not([disabled]), textarea, input, select, [tabindex]:not([tabindex="-1"])'
      );
      if (focusable.length === 0) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      window.clearTimeout(focusTimer);
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = originalOverflow;
      previouslyFocused?.focus?.();
    };
  }, [open]);

  if (typeof document === "undefined") return null;

  return createPortal(
    <AnimatePresence>
      {open && (
        <motion.div
          className="fixed inset-0 z-[60] flex items-end justify-center bg-forest/45 p-0 backdrop-blur-[2px] sm:items-center sm:p-4"
          initial="hidden"
          animate="visible"
          exit="hidden"
          variants={modalOverlay}
          transition={reducedMotion ? { duration: 0.01 } : { duration: 0.18 }}
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) onClose();
          }}
        >
          <motion.div
            ref={contentRef}
            role="dialog"
            aria-modal="true"
            aria-labelledby={title ? titleId : undefined}
            tabIndex={-1}
            className={cn(
              "flex max-h-[92vh] w-full flex-col overflow-hidden rounded-t-xl border border-line/70 bg-card shadow-lg outline-none sm:rounded-xl",
              SIZE[size]
            )}
            variants={modalContent}
            transition={reducedMotion ? { duration: 0.01 } : undefined}
          >
            {title && (
              <div className="flex items-start justify-between gap-4 border-b border-hairline px-6 py-4">
                <div className="min-w-0">
                  <h2 id={titleId} className="font-serif text-2xl font-semibold leading-tight text-ink">
                    {title}
                  </h2>
                  {description && <p className="mt-1 text-sm text-taupe">{description}</p>}
                </div>
                <button
                  type="button"
                  data-modal-close
                  onClick={onClose}
                  className="-mr-2 rounded-sm p-2 text-taupe transition-colors hover:bg-surface hover:text-ink"
                  aria-label={t("Close")}
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
            )}
            <div className={cn("overflow-y-auto scrollbar-thin", title ? "px-6 py-5" : "p-6")}>{children}</div>
            {footer && (
              <div className="flex flex-col-reverse gap-2 border-t border-hairline bg-surface/50 px-6 py-3.5 sm:flex-row sm:items-center sm:justify-end">
                {footer}
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}
