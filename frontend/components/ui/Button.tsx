import { ButtonHTMLAttributes, forwardRef } from "react";
import { Loader2 } from "lucide-react";
import { cn } from "./cn";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "danger-ghost" | "champagne";
type Size = "sm" | "md" | "lg" | "icon";

const VARIANT: Record<Variant, string> = {
  primary:
    "bg-accent text-white shadow-xs hover:bg-accent/90 active:bg-accent disabled:bg-accent/50",
  secondary:
    "border border-line bg-card text-ink shadow-xs hover:border-accent/40 hover:bg-surface/60 disabled:text-taupe",
  ghost: "text-ink hover:bg-ink/[0.05] disabled:text-taupe",
  danger: "bg-danger text-white shadow-xs hover:bg-danger/90 disabled:bg-danger/50",
  "danger-ghost": "text-danger hover:bg-danger-light disabled:text-danger/50",
  champagne: "bg-champagne text-forest shadow-xs hover:bg-champagne/90 disabled:bg-champagne/50",
};

const SIZE: Record<Size, string> = {
  sm: "h-8 gap-1.5 rounded-sm px-3 text-[13px]",
  md: "h-10 gap-2 rounded-sm px-4 text-sm",
  lg: "h-12 gap-2 rounded-md px-6 text-[15px]",
  icon: "h-9 w-9 rounded-sm",
};

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
}

const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { variant = "primary", size = "md", loading = false, className, children, disabled, type = "button", ...props },
  ref
) {
  return (
    <button
      ref={ref}
      type={type}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={cn(
        "inline-flex shrink-0 select-none items-center justify-center whitespace-nowrap font-medium transition-[background-color,border-color,color,box-shadow,transform] duration-150 active:translate-y-px disabled:cursor-not-allowed disabled:active:translate-y-0",
        VARIANT[variant],
        SIZE[size],
        className
      )}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
});

export default Button;

/** Class string for links that should look like buttons. */
export function buttonClasses(variant: Variant = "primary", size: Size = "md", className?: string): string {
  return cn(
    "inline-flex shrink-0 items-center justify-center whitespace-nowrap font-medium transition-colors duration-150",
    VARIANT[variant],
    SIZE[size],
    className
  );
}
