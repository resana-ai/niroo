import { SectionTitle } from "@resana/ui/section-title";
import { cx } from "@resana/ui/cx";
import type { ReactNode } from "react";
import { Link } from "@/i18n/navigation";

export function PeriodFilter({
  label,
  value,
  options,
}: {
  label: string;
  value: number;
  options: { days: number; label: string }[];
}) {
  return (
    <nav
      aria-label={label}
      className="flex w-fit gap-1 rounded-full bg-fg/5 p-1 text-sm font-semibold"
    >
      {options.map((option) => (
        <Link
          key={option.days}
          href={option.days === 90 ? "/insights" : `/insights?days=${option.days}`}
          aria-current={option.days === value ? "page" : undefined}
          className={cx(
            "rounded-full px-4 py-1.5 transition",
            option.days === value ? "bg-surface shadow-soft" : "text-muted hover:text-fg",
          )}
        >
          {option.label}
        </Link>
      ))}
    </nav>
  );
}

export function StatTile({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="flex flex-col gap-1 rounded-card border border-line bg-surface p-4 shadow-soft">
      <p className="text-sm text-muted">{label}</p>
      <p className="text-2xl font-bold tracking-tight">{value}</p>
      {hint ? <p className="text-xs leading-5 text-muted">{hint}</p> : null}
    </div>
  );
}

export function Card({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <section className="flex flex-col gap-4 rounded-card border border-line bg-surface p-5 shadow-soft">
      <div>
        <SectionTitle className="font-bold">{title}</SectionTitle>
        {description ? <p className="text-sm text-muted">{description}</p> : null}
      </div>
      {children}
    </section>
  );
}

export function Funnel({
  label,
  stages,
}: {
  label: string;
  stages: { key: string; label: string; value: number; share: string }[];
}) {
  const top = Math.max(1, ...stages.map((s) => s.value));
  return (
    <ol aria-label={label} className="flex flex-col gap-3">
      {stages.map((stage) => (
        <li key={stage.key} className="grid grid-cols-[8.5rem_1fr] items-center gap-3 text-sm">
          <span className="text-muted">{stage.label}</span>
          <span className="flex items-center gap-2">
            <span
              className="block h-5 min-w-1 rounded-e bg-[var(--chart-1)]"
              style={{ width: `${(stage.value / top) * 80}%` }}
            />
            <span className="shrink-0 font-semibold tabular-nums">
              {stage.value.toLocaleString("en")}
              <span className="ms-1.5 font-normal text-muted">{stage.share}</span>
            </span>
          </span>
        </li>
      ))}
    </ol>
  );
}

const BAND_COLOR = {
  strong: "bg-[var(--chart-strong)]",
  possible: "bg-[var(--chart-possible)]",
  weak: "bg-[var(--chart-weak)]",
} as const;

export function Quality({
  label,
  empty,
  bands,
}: {
  label: string;
  empty: string;
  bands: { key: keyof typeof BAND_COLOR; label: string; value: number; share: string }[];
}) {
  const total = bands.reduce((sum, band) => sum + band.value, 0);
  if (!total) return <p className="text-sm text-muted">{empty}</p>;
  return (
    <div className="flex flex-col gap-3">
      <div role="img" aria-label={label} className="flex h-4 gap-0.5 overflow-hidden rounded">
        {bands
          .filter((band) => band.value)
          .map((band) => (
            <span
              key={band.key}
              className={cx("block h-full", BAND_COLOR[band.key])}
              style={{ width: `${(band.value / total) * 100}%` }}
            />
          ))}
      </div>
      <ul className="flex flex-wrap gap-x-5 gap-y-1 text-sm">
        {bands.map((band) => (
          <li key={band.key} className="flex items-center gap-2">
            <span aria-hidden className={cx("size-2.5 rounded-sm", BAND_COLOR[band.key])} />
            <span className="text-muted">{band.label}</span>
            <span className="font-semibold tabular-nums">{band.value}</span>
            <span className="text-muted">{band.share}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function SourcesTable({
  heads,
  rows,
  empty,
}: {
  heads: [string, string, string, string, string];
  rows: {
    key: string;
    name: string;
    applied: number;
    screened: number;
    strong: number;
    hired: number;
  }[];
  empty: string;
}) {
  if (!rows.length) return <p className="text-sm text-muted">{empty}</p>;
  const top = Math.max(1, ...rows.map((r) => r.strong));
  return (
    <div className="-mx-5 overflow-x-auto px-5">
      <table className="w-full min-w-[28rem] text-sm">
        <thead>
          <tr className="text-muted">
            {heads.map((head, index) => (
              <th
                key={head}
                scope="col"
                className={cx("pb-2 font-medium", index ? "text-end" : "text-start")}
              >
                {head}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="tabular-nums">
          {rows.map((row) => (
            <tr key={row.key} className="border-t border-line">
              <th scope="row" className="py-2.5 text-start font-semibold">
                {row.name}
              </th>
              <td className="py-2.5 text-end">{row.applied}</td>
              <td className="py-2.5 text-end">{row.screened}</td>
              <td className="py-2.5">
                <span className="flex items-center justify-end gap-2">
                  <span
                    aria-hidden
                    className="block h-2 rounded-e bg-[var(--chart-1)]"
                    style={{ width: `${(row.strong / top) * 3}rem` }}
                  />
                  <span className="w-6 text-end font-semibold">{row.strong}</span>
                </span>
              </td>
              <td className="py-2.5 text-end">{row.hired}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
