import { InputHTMLAttributes, forwardRef } from "react";
import { cn } from "./cn";

export const controlClasses =
  "w-full rounded-sm border border-line bg-card px-3 text-sm text-ink shadow-xs transition-[border-color,box-shadow] placeholder:text-taupe/70 hover:border-taupe/40 focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/10 disabled:cursor-not-allowed disabled:bg-surface disabled:text-taupe aria-[invalid=true]:border-danger aria-[invalid=true]:focus:ring-danger/10";

const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input(
  { className, ...props },
  ref
) {
  return <input ref={ref} className={cn(controlClasses, "h-10", className)} {...props} />;
});

export default Input;
