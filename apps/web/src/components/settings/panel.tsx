import { SectionTitle } from "@resana/ui/section-title";
import type { ReactNode } from "react";

export function Panel({
  title,
  icon,
  description,
  children,
  footer,
}: {
  title: ReactNode;
  icon?: ReactNode;
  description?: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <section className="animate-rise overflow-hidden rounded-card border border-line bg-surface shadow-soft">
      <div className="border-b border-line px-5 py-4 sm:px-6">
        <SectionTitle icon={icon} className="text-lg font-bold">
          {title}
        </SectionTitle>
        {description ? <p className="mt-1 text-sm leading-7 text-muted">{description}</p> : null}
      </div>
      <div className="px-5 py-5 sm:px-6">{children}</div>
      {footer ? (
        <div className="flex flex-wrap items-center justify-end gap-2 border-t border-line bg-raised px-5 py-3 sm:px-6">
          {footer}
        </div>
      ) : null}
    </section>
  );
}
