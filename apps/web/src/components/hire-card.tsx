import { ArrowLeft, Clock, MapPin, UserRoundCheck, Users } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { HireState } from "@/components/badges";
import { Link } from "@/i18n/navigation";
import type { Hire } from "@/lib/api/types";
import { formatNumber, formatSchedule, formatShortDate, type Locale } from "@/lib/format";

export function HireCard({ hire }: { hire: Hire }) {
  const t = useTranslations("hires");
  const steps = useTranslations("nextStep");
  const locale = useLocale() as Locale;
  const counts = hire.counts;
  const where = [hire.city, hire.area].filter(Boolean).join(", ");
  return (
    <Link
      href={`/hires/${hire.id}`}
      className="hire-entry group relative flex flex-col gap-4 border-y border-line py-5 transition-colors duration-150 hover:bg-surface/50"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="truncate text-lg font-bold">
            <bdi>{hire.role_title || t("untitled")}</bdi>
          </h3>
          <p className="mt-0.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
            {where ? (
              <span className="inline-flex items-center gap-1">
                <MapPin className="size-3.5" aria-hidden />
                {where}
              </span>
            ) : null}
            {hire.manager ? (
              <span className="inline-flex min-w-0 items-center gap-1">
                <UserRoundCheck className="size-3.5 shrink-0" aria-hidden />
                <span className="sr-only">
                  {locale === "fa" ? "مدیر پروژه " : "Project manager "}
                </span>
                <bdi className="truncate">{hire.manager.name}</bdi>
              </span>
            ) : null}
            {hire.schedule.label ? (
              <span className="inline-flex items-center gap-1">
                <Clock className="size-3.5" aria-hidden />
                {formatSchedule(hire.schedule, locale)}
              </span>
            ) : null}
          </p>
        </div>
        <HireState state={hire.state} />
      </div>
      <dl className="grid grid-cols-3 gap-3">
        {(
          [
            ["candidates", counts.candidates],
            ["completed", counts.completed],
            ["shortlisted", counts.shortlisted],
          ] as const
        ).map(([key, value]) => (
          <div key={key} className="flex flex-wrap items-center gap-2">
            <dt className="text-xs text-muted">{t(`counts.${key}`)}</dt>
            <dd className="text-base font-semibold tabular-nums">{formatNumber(value, locale)}</dd>
          </div>
        ))}
      </dl>
      <div className="flex items-center justify-between gap-3 text-sm text-accent">
        <span className="font-medium">{steps(hire.state)}</span>
        <span className="flex items-center gap-2 text-muted">
          {hire.expires_at ? (
            <span>{t("until", { date: formatShortDate(hire.expires_at, locale) })}</span>
          ) : null}
          <ArrowLeft
            className="size-4 transition-transform group-hover:-translate-x-0.5 ltr:rotate-180 ltr:group-hover:translate-x-0.5"
            aria-hidden
          />
        </span>
      </div>
      {counts.pending_approvals ? (
        <span className="absolute top-5 end-28 hidden items-center gap-1 text-xs font-semibold text-copper-700 sm:inline-flex dark:text-copper">
          <Users className="size-3.5" aria-hidden />
          {t("waitingApprovals", { count: counts.pending_approvals })}
        </span>
      ) : null}
    </Link>
  );
}
