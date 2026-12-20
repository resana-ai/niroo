"use client";

import { type KeyboardEvent, type ReactNode, useRef } from "react";
import { cx } from "./cx";

export interface SegmentOption<T extends string> {
  value: T;
  label: string;
  /** Decoration before the label, such as a platform's logo. */
  icon?: ReactNode;
  tone?: "sky" | "copper" | "danger" | "neutral";
}

const active: Record<string, string> = {
  sky: "bg-sky/18 text-accent",
  copper: "bg-copper/20 text-copper-700 dark:text-copper",
  danger: "bg-red-copper/15 text-red-copper-700 dark:text-red-copper",
  neutral: "bg-fg text-bg",
};

export function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
  size = "md",
  disabled,
}: {
  options: SegmentOption<T>[];
  value: T | null;
  onChange: (value: T) => void;
  label: string;
  size?: "sm" | "md";
  disabled?: boolean;
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const move = (event: KeyboardEvent, index: number) => {
    const rtl = getComputedStyle(event.currentTarget).direction === "rtl";
    const forward = rtl ? "ArrowLeft" : "ArrowRight";
    const back = rtl ? "ArrowRight" : "ArrowLeft";
    if (event.key !== forward && event.key !== back) return;
    event.preventDefault();
    const next = (index + (event.key === forward ? 1 : -1) + options.length) % options.length;
    const option = options[next];
    if (option) {
      refs.current[next]?.focus();
      onChange(option.value);
    }
  };
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex rounded-control bg-fg/5 p-1">
      {options.map((option, index) => {
        const selected = option.value === value;
        return (
          <button
            key={option.value}
            ref={(el) => {
              refs.current[index] = el;
            }}
            type="button"
            role="radio"
            aria-checked={selected}
            tabIndex={selected || (value === null && index === 0) ? 0 : -1}
            disabled={disabled}
            onKeyDown={(event) => move(event, index)}
            onClick={() => onChange(option.value)}
            className={cx(
              "inline-flex items-center justify-center gap-1.5 rounded-[0.6rem] font-semibold transition-colors duration-150 focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-accent",
              size === "sm" ? "px-2.5 py-1 text-xs" : "px-3.5 py-1.5 text-sm",
              selected ? active[option.tone ?? "neutral"] : "text-muted hover:text-fg",
            )}
          >
            {option.icon ? <span aria-hidden className="inline-flex shrink-0">{option.icon}</span> : null}
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
