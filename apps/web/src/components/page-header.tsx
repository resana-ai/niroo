import type { Device } from "@resana/ui/iso/devices";
import { PageArt } from "@resana/ui/page-art";
import { SectionTitle } from "@resana/ui/section-title";
import type { ReactNode } from "react";

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  device,
}: {
  eyebrow?: ReactNode;
  device?: Device | false;
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <header className="mb-8 flex animate-rise flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="flex min-w-0 items-center gap-4">
        <PageArt title={title} description={description} device={device} />
        <div className="min-w-0">
          {eyebrow ? <p className="mb-1 text-sm font-medium text-muted">{eyebrow}</p> : null}
          <h1 className="text-balance text-2xl font-bold tracking-tight sm:text-3xl">{title}</h1>
          {description ? (
            <p className="mt-2 max-w-prose text-pretty text-muted">{description}</p>
          ) : null}
        </div>
      </div>
      {actions ? <div className="flex shrink-0 flex-wrap gap-2">{actions}</div> : null}
    </header>
  );
}

export function Section({
  title,
  description,
  actions,
  children,
  className,
}: {
  title: ReactNode;
  description?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`animate-rise ${className ?? ""}`}>
      <div className="mb-3 flex items-end justify-between gap-3">
        <div>
          <SectionTitle className="text-lg font-bold">{title}</SectionTitle>
          {description ? <p className="text-sm text-muted">{description}</p> : null}
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}
