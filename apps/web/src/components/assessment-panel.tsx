import { CircleCheck, CircleDashed, CircleHelp, CircleX, Quote, Scale } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { Band } from "@/components/badges";
import { ScoreRing } from "@/components/score-ring";
import type { CandidateDetail } from "@/lib/api/types";
import { relativeTime, type Locale } from "@/lib/format";

export const VERDICT = {
  meets: { icon: CircleCheck, className: "text-success-700 dark:text-success" },
  partial: { icon: CircleDashed, className: "text-copper-700 dark:text-copper" },
  not_met: { icon: CircleX, className: "text-red-copper-700 dark:text-red-copper" },
  unknown: { icon: CircleHelp, className: "text-muted" },
} as const;

export function AssessmentPanel({
  assessment,
  pending,
}: {
  assessment: NonNullable<CandidateDetail["assessment"]>;
  pending: boolean;
}) {
  const t = useTranslations("candidate.assessment");
  const locale = useLocale() as Locale;
  return (
    <section className="animate-rise overflow-hidden rounded-card border border-line bg-surface shadow-soft">
      <div className="flex items-center gap-4 border-b border-line p-5">
        <ScoreRing score={assessment.match_score} label={t("score")} size={68} />
        <div className="min-w-0 flex-1">
          <p className="flex flex-wrap items-center gap-2 text-lg font-bold">
            {t("title")}
            <Band band={assessment.band} />
          </p>
          <p className="mt-1 text-sm leading-7 text-muted">{pending ? t("updating") : t("body")}</p>
        </div>
      </div>
      <ul className="flex flex-col divide-y divide-line">
        {assessment.criteria.map((criterion) => {
          const verdict = VERDICT[criterion.verdict as keyof typeof VERDICT] ?? VERDICT.unknown;
          const Icon = verdict.icon;
          return (
            <li key={criterion.question_key} className="flex gap-3 p-5">
              <Icon className={`mt-1 size-5 shrink-0 ${verdict.className}`} aria-hidden />
              <div className="min-w-0 flex-1">
                <p className="flex flex-wrap items-center gap-2 font-semibold leading-7">
                  {criterion.reason ?? criterion.concern ?? criterion.criterion}
                  <span className="sr-only">{t(`verdicts.${criterion.verdict}`)}</span>
                  <span
                    role="img"
                    className="inline-flex gap-0.5"
                    title={t("weight", { count: criterion.weight })}
                    aria-label={t("weight", { count: criterion.weight })}
                  >
                    {[1, 2, 3].map((dot) => (
                      <span
                        key={dot}
                        className={`size-1.5 rounded-full ${dot <= criterion.weight ? "bg-violet" : "bg-fg/12"}`}
                      />
                    ))}
                  </span>
                </p>
                {criterion.reason && criterion.concern ? (
                  <p className="text-sm text-muted">{criterion.concern}</p>
                ) : null}
                {criterion.evidence ? (
                  <blockquote className="mt-2 flex gap-2 rounded-control bg-fg/4 px-3 py-2 text-sm leading-7">
                    <Quote
                      className="mt-1 size-3.5 shrink-0 text-muted rtl:-scale-x-100"
                      aria-hidden
                    />
                    <span>
                      <span className="sr-only">{t("evidence")}: </span>
                      {criterion.evidence}
                    </span>
                  </blockquote>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
      <footer className="flex flex-wrap items-center gap-2 border-t border-line bg-raised px-5 py-3 text-xs text-muted">
        <Scale className="size-4" aria-hidden />
        <span className="flex-1">{t("fair")}</span>
        <span className="latin" title={t("versions")}>
          {assessment.model_version} · {assessment.prompt_version}
        </span>
        <span>{relativeTime(assessment.created_at, locale)}</span>
      </footer>
    </section>
  );
}
