"use client";

import { ReactNode } from "react";
import { cn } from "./cn";
import { useT } from "@/lib/i18n/client";

interface FieldProps {
  label: string;
  htmlFor?: string;
  hint?: ReactNode;
  error?: string | null;
  optional?: boolean;
  className?: string;
  children: ReactNode;
}

/** Label + control + hint/error, with consistent spacing. */
export default function Field({ label, htmlFor, hint, error, optional, className, children }: FieldProps) {
  const t = useT();
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <label htmlFor={htmlFor} className="flex items-baseline justify-between text-[13px] font-medium text-ink">
        <span>{label}</span>
        {optional && <span className="text-xs font-normal text-taupe">{t("Optional")}</span>}
      </label>
      {children}
      {error ? (
        <p className="text-xs text-danger" role="alert">
          {error}
        </p>
      ) : hint ? (
        <p className="text-xs text-taupe">{hint}</p>
      ) : null}
    </div>
  );
}
