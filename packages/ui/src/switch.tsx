"use client";

import { cx } from "./cx";

export function Switch({
  checked,
  onChange,
  label,
  description,
  disabled,
  id,
}: {
  checked: boolean;
  onChange: (value: boolean) => void;
  label: string;
  description?: string;
  disabled?: boolean;
  id?: string;
}) {
  return (
    <div className="flex items-start justify-between gap-4">
      <div className="min-w-0">
        <span className="block text-[15px] font-medium" id={id ? `${id}-label` : undefined}>
          {label}
        </span>
        {description ? (
          <span className="mt-0.5 block text-sm text-muted">{description}</span>
        ) : null}
      </div>
      <button
        type="button"
        role="switch"
        id={id}
        aria-checked={checked}
        aria-label={label}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cx(
          "relative inline-flex h-7 w-12 shrink-0 items-center rounded-full transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:opacity-50",
          checked ? "bg-fg" : "bg-fg/15",
        )}
      >
        <span
          aria-hidden
          className={cx(
            "absolute top-1 size-5 rounded-full shadow transition-[inset-inline-start] duration-200 ease-flow",
            checked ? "start-6 bg-bg" : "start-1 bg-white",
          )}
        />
      </button>
    </div>
  );
}
