import { Avatar } from "@resana/ui/avatar";
import { ChevronLeft, FileText, Hourglass, Mic } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { Band, CandidateStatus } from "@/components/badges";
import { Link } from "@/i18n/navigation";
import type { CandidateItem } from "@/lib/api/types";
import { formatNumber, relativeTime, type Locale } from "@/lib/format";

export function CandidateRow({ candidate, index }: { candidate: CandidateItem; index: number }) {
  const t = useTranslations("candidates");
  const channels = useTranslations("hire.channels");
  const locale = useLocale() as Locale;
  const channel = channels.has(candidate.channel) ? channels(candidate.channel) : candidate.channel;
  return (
    <li style={{ animation: `rise 320ms var(--ease-flow) ${Math.min(index, 10) * 30}ms both` }}>
      <Link
        href={`/candidates/${candidate.id}`}
        className="group flex items-center gap-3 px-4 py-3.5 transition-colors hover:bg-fg/3 sm:gap-4 sm:px-5"
      >
        <Avatar name={candidate.display_name} size={42} />
        <div className="min-w-0 flex-1">
          <p className="flex flex-wrap items-center gap-2">
            <span className="truncate font-semibold">{candidate.display_name}</span>
            <CandidateStatus status={candidate.status} />
            <Band band={candidate.band} />
          </p>
          <p className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
            <span>
              {t(`source.${candidate.added_by === "owner" ? "owner" : "self"}`, { channel })}
            </span>
            <span>{relativeTime(candidate.completed_at ?? candidate.created_at, locale)}</span>
            {candidate.has_cv ? (
              <span className="inline-flex items-center gap-1">
                <FileText className="size-3.5" aria-hidden />
                {t("cv")}
              </span>
            ) : null}
            {candidate.assessment_pending ? (
              <span className="inline-flex items-center gap-1 text-copper-700 dark:text-copper">
                <Hourglass className="size-3.5" aria-hidden />
                {t("assessing")}
              </span>
            ) : null}
            {!candidate.completed && candidate.status === "screening" ? (
              <span className="inline-flex items-center gap-1 text-accent">
                <Mic className="size-3.5" aria-hidden />
                {t("inConversation")}
              </span>
            ) : null}
          </p>
        </div>
        {candidate.score !== null ? (
          <div className="hidden text-center sm:block" title={t("scoreHint")}>
            <p className="text-lg font-bold tabular-nums">
              {formatNumber(Math.round(candidate.score * 100), locale)}
            </p>
            <p className="text-[11px] text-muted">{t("score")}</p>
          </div>
        ) : null}
        <ChevronLeft
          className="size-5 shrink-0 text-muted transition-transform group-hover:-translate-x-0.5 ltr:rotate-180 ltr:group-hover:translate-x-0.5"
          aria-hidden
        />
      </Link>
    </li>
  );
}
