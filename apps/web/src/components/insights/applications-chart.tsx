"use client";

import { useState } from "react";

export interface Column {
  label: string;
  applied: number;
  screened: number;
}

function niceMax(value: number): number {
  if (value <= 4) return 4;
  const power = 10 ** Math.floor(Math.log10(value));
  const step = [1, 2, 2.5, 5, 10].find((m) => m * power >= value) ?? 10;
  return step * power;
}

export function ApplicationsChart({
  columns,
  title,
  tooltip,
  table,
  heads,
}: {
  columns: Column[];
  title: string;
  tooltip: string[];
  table: string;
  heads: [string, string, string];
}) {
  const [active, setActive] = useState<number | null>(null);
  const top = niceMax(Math.max(0, ...columns.map((c) => c.applied)));
  const ticks = [top, top / 2, 0];
  const marks = new Set([0, Math.floor((columns.length - 1) / 2), columns.length - 1]);
  const current = active === null ? undefined : columns[active];
  const edge =
    active === null || columns.length < 5
      ? "middle"
      : active < columns.length * 0.2
        ? "start"
        : active >= columns.length * 0.8
          ? "end"
          : "middle";
  return (
    <figure className="flex flex-col gap-3">
      <div className="relative flex h-44 gap-3">
        <div className="flex w-8 shrink-0 flex-col justify-between text-end text-xs text-muted tabular-nums">
          {ticks.map((tick) => (
            <span key={tick} className="-translate-y-1/2 first:translate-y-0 last:translate-y-0">
              {tick.toLocaleString("en")}
            </span>
          ))}
        </div>
        <div className="relative flex-1" onPointerLeave={() => setActive(null)}>
          {ticks.map((tick) => (
            <span
              key={tick}
              aria-hidden
              className="absolute inset-x-0 h-px bg-line"
              style={{ top: `${(1 - tick / top) * 100}%` }}
            />
          ))}
          <ol aria-label={title} className="absolute inset-0 flex items-end">
            {columns.map((column, index) => (
              <li key={column.label} className="flex h-full flex-1 justify-center">
                <button
                  type="button"
                  aria-label={`${column.label}: ${tooltip[index]}`}
                  onPointerEnter={() => setActive(index)}
                  onFocus={() => setActive(index)}
                  onBlur={() => setActive(null)}
                  className="group flex h-full w-full items-end justify-center rounded-sm outline-offset-2"
                >
                  <span
                    className={`block w-full max-w-6 rounded-t bg-[var(--chart-1)] transition-opacity ${
                      active !== null && active !== index ? "opacity-45" : ""
                    }`}
                    style={{ height: `${(column.applied / top) * 100}%` }}
                  />
                </button>
              </li>
            ))}
          </ol>
          {current && active !== null ? (
            <div
              role="status"
              className={`pointer-events-none absolute top-0 z-10 whitespace-nowrap rounded-control border border-line bg-surface px-3 py-2 text-xs shadow-soft ${
                edge === "start" ? "" : edge === "end" ? "-translate-x-full" : "-translate-x-1/2"
              }`}
              style={{
                left: `${((edge === "start" ? active : edge === "end" ? active + 1 : active + 0.5) / columns.length) * 100}%`,
              }}
            >
              <p className="text-sm font-bold text-fg">{tooltip[active]}</p>
              <p className="text-muted">{current.label}</p>
            </div>
          ) : null}
        </div>
      </div>
      <div aria-hidden className="relative ms-11 h-4 text-xs text-muted">
        {[...marks].map((index) => (
          <span
            key={index}
            className={`absolute whitespace-nowrap ${
              index === 0 ? "start-0" : index === columns.length - 1 ? "end-0" : "-translate-x-1/2"
            }`}
            style={
              index === 0 || index === columns.length - 1
                ? undefined
                : { left: `${((index + 0.5) / columns.length) * 100}%` }
            }
          >
            {columns[index]?.label}
          </span>
        ))}
      </div>
      <details className="ms-11 text-sm">
        <summary className="cursor-pointer text-muted hover:text-fg">{table}</summary>
        <table className="mt-2 w-full text-start text-sm">
          <thead>
            <tr className="text-muted">
              {heads.map((head) => (
                <th key={head} scope="col" className="py-1 text-start font-medium">
                  {head}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="tabular-nums">
            {columns.map((column) => (
              <tr key={column.label} className="border-t border-line">
                <td className="py-1">{column.label}</td>
                <td className="py-1">{column.applied}</td>
                <td className="py-1">{column.screened}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
