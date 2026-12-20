import type { HTMLAttributes, ReactNode } from "react";
import { cx } from "./cx";
import { SectionTitle } from "./section-title";

export function Card({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      className={cx(
        "rounded-card border border-line bg-surface shadow-[0_1px_0_rgb(11_16_32/0.02)] dark:shadow-none",
        className,
      )}
      {...props}
    />
  );
}

export function CardHeader({
  title,
  description,
  action,
  className,
}: {
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cx("flex items-start justify-between gap-4 p-5 pb-0 sm:p-6 sm:pb-0", className)}
    >
      <div className="min-w-0">
        <SectionTitle className="text-lg font-bold leading-snug">{title}</SectionTitle>
        {description ? <p className="mt-1 text-sm text-muted">{description}</p> : null}
      </div>
      {action ? <div className="shrink-0">{action}</div> : null}
    </div>
  );
}

export function CardBody({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cx("p-5 sm:p-6", className)} {...props} />;
}
