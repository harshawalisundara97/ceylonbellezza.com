"use client";

import { useEffect, useRef, useState } from "react";
import { ImageOff, Scissors } from "lucide-react";
import { cn } from "./cn";

interface SmartImageProps {
  src?: string | null;
  alt: string;
  className?: string;
  imgClassName?: string;
  /** Text shown in the fallback panel, e.g. a salon name. */
  fallbackLabel?: string;
  eager?: boolean;
}

/**
 * Image with a designed fallback: if the URL is missing or fails, a branded
 * panel is shown instead of a broken-image icon.
 */
export default function SmartImage({ src, alt, className, imgClassName, fallbackLabel, eager }: SmartImageProps) {
  const [failed, setFailed] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const imgRef = useRef<HTMLImageElement>(null);
  const showImage = Boolean(src) && !failed;
  useEffect(() => {
    setFailed(false);
    setLoaded(false);
  }, [src]);
  // The image may finish (or fail) before hydration attaches onLoad/onError.
  useEffect(() => {
    const img = imgRef.current;
    if (!img || !img.complete) return;
    if (img.naturalWidth === 0) setFailed(true);
    else setLoaded(true);
  }, [src, showImage]);

  return (
    <div className={cn("relative overflow-hidden bg-surface", className)}>
      {showImage ? (
        <>
          {!loaded && <div className="absolute inset-0 animate-pulse bg-gradient-to-br from-surface to-hairline" aria-hidden />}
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            ref={imgRef}
            src={src as string}
            alt={alt}
            loading={eager ? "eager" : "lazy"}
            decoding="async"
            onLoad={() => setLoaded(true)}
            onError={() => setFailed(true)}
            className={cn(
              "h-full w-full object-cover transition-opacity duration-500",
              loaded ? "opacity-100" : "opacity-0",
              imgClassName
            )}
          />
        </>
      ) : (
        <div
          className="absolute inset-0 flex flex-col items-center justify-center gap-2 bg-gradient-to-br from-accent via-accent to-forest text-champagne-light"
          role="img"
          aria-label={alt}
        >
          <div
            className="absolute inset-0 opacity-[0.07]"
            style={{
              backgroundImage:
                "radial-gradient(circle at 1px 1px, rgb(255 255 255) 1px, transparent 0)",
              backgroundSize: "14px 14px",
            }}
            aria-hidden
          />
          {src && failed ? <ImageOff className="h-6 w-6 opacity-70" aria-hidden /> : <Scissors className="h-6 w-6 opacity-70" aria-hidden />}
          {fallbackLabel && (
            <span className="relative max-w-[80%] truncate text-center font-serif text-lg italic text-champagne-light/90">
              {fallbackLabel}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
