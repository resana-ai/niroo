import { cx } from "./cx";

export function Progress({
  value,
  max = 100,
  label,
  className,
}: {
  value: number;
  max?: number;
  label: string;
  className?: string;
}) {
  const percent = Math.max(0, Math.min(100, max ? (value / max) * 100 : 0));
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={max}
      aria-valuenow={value}
      className={cx("h-2 w-full overflow-hidden rounded-full bg-fg/8", className)}
    >
      <div
        className="h-full rounded-full bg-flow transition-[width] duration-500 ease-flow"
        style={{ width: `${percent}%` }}
      />
    </div>
  );
}
