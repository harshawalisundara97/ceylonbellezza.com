import { TextareaHTMLAttributes, forwardRef } from "react";
import { controlClasses } from "./Input";
import { cn } from "./cn";

const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea(
  { className, ...props },
  ref
) {
  return <textarea ref={ref} className={cn(controlClasses, "min-h-[96px] py-2.5 leading-relaxed", className)} {...props} />;
});

export default Textarea;
