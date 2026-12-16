"use client";

import { useEffect, useRef, useState } from "react";
import { cn } from "./cn";

const TONES = [
  "bg-accent-light text-accent",
  "bg-champagne-light text-[#7A5E1F]",
  "bg-info-light text-info",
  "bg-success-light text-success",
  "bg-danger-light text-danger",
  "bg-warning-light text-warning",
];

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "?";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function toneFor(name: string): string {
  let hash = 0;
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) >>> 0;
  return TONES[hash % TONES.length];
}

const SIZE = {
  xs: "h-6 w-6 text-[10px]",
  sm: "h-8 w-8 text-xs",
  md: "h-10 w-10 text-sm",
  lg: "h-14 w-14 text-base",
  xl: "h-20 w-20 text-xl",
};

interface AvatarProps {
  name: string;
  src?: string | null;
  size?: keyof typeof SIZE;
  className?: string;
}

/** Photo avatar that falls back to coloured initials when there is no photo or it fails to load. */
export default function Avatar({ name, src, size = "md", className }: AvatarProps) {
  const [failed, setFailed] = useState(false);
  const imgRef = useRef<HTMLImageElement>(null);
  const showImage = src && !failed;
  // An image can fail before hydration attaches onError; catch that case too.
  useEffect(() => {
    setFailed(false);
  }, [src]);
  useEffect(() => {
    const img = imgRef.current;
    if (img && img.complete && img.naturalWidth === 0) setFailed(true);
  }, [src, showImage]);
  return (
    <span
      className={cn(
        "relative inline-flex shrink-0 items-center justify-center overflow-hidden rounded-full font-semibold ring-2 ring-card",
        SIZE[size],
        !showImage && toneFor(name),
        className
      )}
      aria-label={name}
      role="img"
    >
      {showImage ? (
        // eslint-disable-next-line @next/next/no-img-element
        <img ref={imgRef} src={src} alt="" className="h-full w-full object-cover" onError={() => setFailed(true)} loading="lazy" />
      ) : (
        <span aria-hidden>{initials(name)}</span>
      )}
    </span>
  );
}
