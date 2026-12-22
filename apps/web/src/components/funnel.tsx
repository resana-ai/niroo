import { useLocale, useTranslations } from "next-intl";
import { formatNumber, formatPercent, type Locale } from "@/lib/format";

const STEPS = ["views", "starts", "completions", "shortlisted", "interviews", "hired"] as const;

export function Funnel({ funnel }: { funnel: Record<(typeof STEPS)[number], number> }) {
  const t = useTranslations("funnel");
  const locale = useLocale() as Locale;
  const top = Math.max(1, ...STEPS.map((step) => funnel[step]));
  return (
    <ol className="flex flex-col gap-2.5" aria-label={t("label")}>
      {STEPS.map((step, index) => {
        const value = funnel[step];
        const width = Math.max(value > 0 ? 6 : 0, Math.round((value / top) * 100));
        const previous = index > 0 ? funnel[STEPS[index - 1] ?? "views"] : 0;
        const rate =
          index > 0 && previous > 0 && value <= previous
            ? Math.round((value / previous) * 100)
            : null;
        return (
          <li key={step} className="grid grid-cols-[6.5rem_1fr_auto] items-center gap-3 text-sm">
            <span className="text-muted">{t(step)}</span>
            <span className="relative h-7 overflow-hidden rounded-full bg-fg/5">
              <span
                className="absolute inset-y-0 start-0 rounded-full bg-[var(--chart-1)] transition-[width] duration-700 ease-[var(--ease-flow)]"
                style={{ width: `${width}%` }}
              />
            </span>
            <span className="min-w-14 text-end font-bold tabular-nums">
              {formatNumber(value, locale)}
              {rate !== null ? (
                <span className="ms-1.5 text-xs font-medium text-muted">
                  {formatPercent(rate, locale)}
                </span>
              ) : null}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
