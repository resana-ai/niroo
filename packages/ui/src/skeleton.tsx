import type { HTMLAttributes } from "react";
import { cx } from "./cx";

export function Skeleton({ className, ...props }: HTMLAttributes<HTMLDivElement>) {
  return (
    <div
      aria-hidden
      className={cx(
        "animate-pulse rounded-control bg-[linear-gradient(90deg,var(--line),color-mix(in_oklab,var(--line)_40%,transparent),var(--line))] motion-reduce:animate-none",
        className,
      )}
      {...props}
    />
  );
}
