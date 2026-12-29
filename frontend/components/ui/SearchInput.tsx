"use client";

import { InputHTMLAttributes } from "react";
import { Search, X } from "lucide-react";
import { controlClasses } from "./Input";
import { cn } from "./cn";
import { useT } from "@/lib/i18n/client";

interface SearchInputProps extends Omit<InputHTMLAttributes<HTMLInputElement>, "onChange" | "value"> {
  value: string;
  onChange: (value: string) => void;
  label: string;
}

export default function SearchInput({ value, onChange, label, className, placeholder, ...props }: SearchInputProps) {
  const t = useT();
  return (
    <div className={cn("relative", className)}>
      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-taupe" aria-hidden />
      <input
        type="search"
        aria-label={label}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder ?? label}
        className={cn(controlClasses, "h-10 pl-9 pr-8 [&::-webkit-search-cancel-button]:hidden")}
        {...props}
      />
      {value && (
        <button
          type="button"
          onClick={() => onChange("")}
          className="absolute right-2 top-1/2 -translate-y-1/2 rounded-sm p-1 text-taupe hover:bg-surface hover:text-ink"
          aria-label={t("Clear search")}
        >
          <X className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  );
}
