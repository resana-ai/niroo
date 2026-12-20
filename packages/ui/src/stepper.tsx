import { cx } from "./cx";

export interface Step {
  key: string;
  label: string;
}

export function Stepper({
  steps,
  current,
  label,
}: {
  steps: Step[];
  current: string;
  label: string;
}) {
  const index = Math.max(
    0,
    steps.findIndex((step) => step.key === current),
  );
  return (
    <ol aria-label={label} className="flex w-full items-center gap-2 overflow-x-auto pb-1">
      {steps.map((step, i) => {
        const done = i < index;
        const active = i === index;
        return (
          <li
            key={step.key}
            className="flex min-w-0 flex-1 items-center gap-2"
            aria-current={active ? "step" : undefined}
          >
            <span
              className={cx(
                "grid size-7 shrink-0 place-items-center rounded-full text-xs font-bold",
                done && "bg-flow text-white",
                active && "bg-fg text-bg ring-4 ring-accent/25",
                !done && !active && "bg-fg/8 text-muted",
              )}
            >
              {new Intl.NumberFormat("fa-IR").format(i + 1)}
            </span>
            <span
              className={cx(
                "truncate text-xs font-medium sm:text-sm",
                active ? "text-fg" : "text-muted",
              )}
            >
              {step.label}
            </span>
            {i < steps.length - 1 ? (
              <span
                aria-hidden
                className={cx("h-px min-w-4 flex-1", done ? "bg-flow" : "bg-line")}
              />
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
