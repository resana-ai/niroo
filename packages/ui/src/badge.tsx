import type { HTMLAttributes } from "react";
import { cx } from "./cx";

export type Tone = "neutral" | "sky" | "violet" | "copper" | "success" | "danger" | "flow";

const tones: Record<Tone, string> = {
  neutral: "bg-fg/6 text-fg",
  sky: "bg-sky/15 text-accent",
  violet: "bg-violet/15 text-violet-700 dark:text-violet",
  copper: "bg-copper/18 text-copper-700 dark:text-copper",
  success: "bg-success/15 text-success-700 dark:text-success",
  danger: "bg-red-copper/15 text-red-copper-700 dark:text-red-copper",
  flow: "bg-flow text-white",
};

export function Badge({
  tone = "neutral",
  dot = false,
  className,
  children,
  ...props
}: HTMLAttributes<HTMLSpanElement> & { tone?: Tone; dot?: boolean }) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-semibold leading-6 whitespace-nowrap",
        tones[tone],
        className,
      )}
      {...props}
    >
      {dot ? <span aria-hidden className="size-1.5 rounded-full bg-current" /> : null}
      {children}
    </span>
  );
}
