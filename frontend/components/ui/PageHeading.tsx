import { HTMLAttributes, ReactNode } from "react";
import { cn } from "./cn";

export default function PageHeading({ className, ...props }: HTMLAttributes<HTMLHeadingElement>) {
  return <h1 className={cn("font-serif text-3xl font-semibold leading-tight text-ink", className)} {...props} />;
}

interface PageHeaderProps {
  title: string;
  eyebrow?: string;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
}

/** Page title block used at the top of every console screen. */
export function PageHeader({ title, eyebrow, description, actions, className }: PageHeaderProps) {
  return (
    <div className={cn("flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between", className)}>
      <div className="min-w-0">
        {eyebrow && (
          <p className="mb-1.5 text-2xs font-semibold uppercase tracking-[0.16em] text-champagne-dark">{eyebrow}</p>
        )}
        <PageHeading className="text-[2rem] sm:text-[2.25rem]">{title}</PageHeading>
        {description && <p className="mt-1.5 max-w-2xl text-sm text-taupe">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}
