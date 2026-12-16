import { HTMLAttributes } from "react";
import { cn } from "./cn";

export default function Skeleton({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cn(
        "animate-shimmer rounded-sm bg-[length:800px_100%] bg-gradient-to-r from-surface via-hairline/80 to-surface",
        className
      )}
      aria-hidden
      {...props}
    />
  );
}
