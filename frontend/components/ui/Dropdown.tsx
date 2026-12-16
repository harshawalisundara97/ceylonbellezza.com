import { SelectHTMLAttributes, forwardRef } from "react";
import { ChevronDown } from "lucide-react";
import { controlClasses } from "./Input";
import { cn } from "./cn";

const Dropdown = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement>>(function Dropdown(
  { className, ...props },
  ref
) {
  return (
    <div className={cn("relative", className?.includes("w-") ? "" : "w-full")}>
      <select ref={ref} className={cn(controlClasses, "h-10 cursor-pointer appearance-none pr-9", className)} {...props} />
      <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2 text-taupe" aria-hidden />
    </div>
  );
});

export default Dropdown;
