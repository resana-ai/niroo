import type { ReactNode } from "react";

export function Stat({
  label,
  value,
  hint,
}: {
  label: ReactNode;
  value: ReactNode;
  hint?: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-1 rounded-control bg-fg/4 px-4 py-3">
      <span className="text-xs font-medium text-muted">{label}</span>
      <span className="font-latin text-2xl font-bold tabular-nums">{value}</span>
      {hint ? <span className="text-xs text-muted">{hint}</span> : null}
    </div>
  );
}
