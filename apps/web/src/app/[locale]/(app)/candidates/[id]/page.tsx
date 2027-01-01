import { Avatar } from "@resana/ui/avatar";
import { ArrowRight, CalendarClock, Mic, Phone } from "lucide-react";
import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import { AssessmentPanel } from "@/components/assessment-panel";
import { Band, CandidateStatus } from "@/components/badges";
import { CandidateDecision } from "@/components/candidate-decision";
import { CandidateNotes } from "@/components/candidate-notes";
import { CvCard } from "@/components/cv-card";
import { MessageCandidate } from "@/components/message-candidate";
import { Section } from "@/components/page-header";
import { ScoreRing } from "@/components/score-ring";
import { Transcript } from "@/components/transcript";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { formatDateTime, formatShortDate, relativeTime, type Locale } from "@/lib/format";
import { Editable } from "@/components/read-only";

export default async function CandidatePage({
  params,
}: {
  params: Promise<{ locale: string; id: string }>;
}) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("candidate");
  const channels = await getTranslations("hire.channels");
  const lang = (await getLocale()) as Locale;
  const client = await api();
  const path = { params: { path: { candidate_id: id } } };
  const [candidate, transcript] = await Promise.all([
    client.GET("/v1/candidates/{candidate_id}", path).then(unwrap),
    client.GET("/v1/candidates/{candidate_id}/transcript", path).then((r) => r.data ?? null),
  ]);
  const hire = unwrap(
    await client.GET("/v1/hires/{hire_id}", { params: { path: { hire_id: candidate.hire_id } } }),
  );
  const channel = channels.has(candidate.channel) ? channels(candidate.channel) : candidate.channel;
  const cv = candidate.cv as {
    file_id: string;
    name: string | null;
    parsed: Record<string, unknown>;
  } | null;
  const decision = candidate.decision as {
    id: string;
    type: string;
    decided_by: string;
    decided_at: string;
    undoable_until: string | null;
  } | null;
  const handoffs = candidate.handoffs as {
    id: string;
    kind: string;
    message: string;
    status: string;
    created_at: string;
  }[];
  const closed =
    ["hired", "rejected", "withdrawn"].includes(candidate.status) ||
    ["completed", "cancelled"].includes(hire.state);

  return (
    <div className="flex flex-col gap-8">
      <header className="animate-rise">
        <Link
          href={`/hires/${candidate.hire_id}/candidates`}
          className="mb-4 inline-flex items-center gap-1.5 text-sm font-semibold text-muted hover:text-fg"
        >
          <ArrowRight className="size-4 ltr:rotate-180" aria-hidden />
          {hire.role_title}
        </Link>
        <div className="flex flex-col gap-5 rounded-card border border-line bg-surface p-5 shadow-soft sm:flex-row sm:items-center">
          <Avatar name={candidate.display_name} size={64} />
          <div className="min-w-0 flex-1">
            <h1 className="text-2xl font-bold tracking-tight">
              {candidate.full_name || candidate.display_name}
            </h1>
            <p className="mt-2 flex flex-wrap items-center gap-2">
              <CandidateStatus status={candidate.status} />
              <Band band={candidate.band} />
              <span className="text-sm text-muted">
                {candidate.added_by === "owner" ? t("addedByYou") : t("cameFrom", { channel })} ·{" "}
                {relativeTime(candidate.created_at, lang)}
              </span>
            </p>
            {candidate.phone ? (
              <a
                href={`tel:${candidate.phone}`}
                className="latin mt-2 inline-flex items-center gap-1.5 text-sm font-medium text-accent hover:underline"
              >
                <Phone className="size-4" aria-hidden />
                {candidate.phone}
              </a>
            ) : null}
          </div>
          {candidate.score !== null ? (
            <ScoreRing score={candidate.score} label={t("match")} />
          ) : null}
        </div>
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <Editable>
            <CandidateDecision
              key={candidate.id}
              candidateId={candidate.id}
              hireId={candidate.hire_id}
              name={candidate.display_name}
              status={candidate.status}
              decision={decision}
              closed={closed}
              booked={candidate.interviews.some((interview) =>
                ["scheduled", "confirmed"].includes(interview.status),
              )}
            />
          </Editable>
          <Editable>
            <MessageCandidate
              key={candidate.id}
              candidateId={candidate.id}
              disabled={!candidate.consent_at || candidate.status === "withdrawn"}
            />
          </Editable>
        </div>
      </header>

      <div className="grid gap-8 lg:grid-cols-[1.6fr_1fr]">
        <div className="flex flex-col gap-8">
          {candidate.assessment ? (
            <AssessmentPanel
              assessment={candidate.assessment}
              pending={candidate.assessment_pending}
            />
          ) : (
            <p className="rounded-card border border-dashed border-line p-6 text-center text-sm text-muted">
              {candidate.assessment_pending
                ? t("assessmentPending")
                : candidate.completed_at
                  ? t("noAssessment")
                  : t("stillTalking")}
            </p>
          )}
          {candidate.answers.length ? (
            <Section title={t("answersTitle")} description={t("answersBody")}>
              <dl className="flex flex-col divide-y divide-line rounded-card border border-line bg-surface">
                {candidate.answers.map((answer) => (
                  <div key={answer.question_id} className="flex flex-col gap-1 p-4">
                    <dt className="text-sm text-muted">{answer.question}</dt>
                    <dd className="flex items-start gap-2 font-medium leading-8">
                      {answer.from_voice ? (
                        <Mic className="mt-2 size-4 shrink-0 text-accent" aria-label={t("voice")} />
                      ) : null}
                      {answer.display || answer.text}
                    </dd>
                  </div>
                ))}
              </dl>
            </Section>
          ) : null}
          {transcript ? (
            <Transcript items={transcript} />
          ) : (
            <p className="rounded-card border border-dashed border-line p-5 text-sm leading-7 text-muted">
              {t("transcriptHidden")}
            </p>
          )}
        </div>
        <aside className="flex flex-col gap-6">
          {cv ? <CvCard candidateId={candidate.id} cv={cv} /> : null}
          {candidate.interviews.length ? (
            <Section title={t("interviewsTitle")}>
              <ul className="flex flex-col gap-2">
                {candidate.interviews.map((interview) => (
                  <li
                    key={interview.id}
                    className="flex items-center gap-3 rounded-control border border-line bg-surface p-3 text-sm"
                  >
                    <CalendarClock className="size-4 shrink-0 text-muted" aria-hidden />
                    <span className="min-w-0 flex-1">
                      {interview.starts_at
                        ? formatDateTime(interview.starts_at, lang)
                        : t("timeNotPicked")}
                    </span>
                    <span className="text-xs text-muted">
                      {t(`interviewStatus.${interview.status}`)}
                    </span>
                  </li>
                ))}
              </ul>
            </Section>
          ) : null}
          {candidate.questions.length || handoffs.length ? (
            <Section title={t("questionsTitle")}>
              <ul className="flex flex-col gap-2 text-sm">
                {candidate.questions.map((question) => (
                  <li
                    key={question.id}
                    className="rounded-control border border-line bg-surface p-3"
                  >
                    <p className="font-medium">{question.text}</p>
                    <p className="mt-1 text-muted">{question.answer ?? t("unanswered")}</p>
                  </li>
                ))}
                {handoffs.map((handoff) => (
                  <li
                    key={handoff.id}
                    className="rounded-control border border-copper/40 bg-copper/8 p-3"
                  >
                    <p className="text-xs font-semibold text-copper-700 dark:text-copper">
                      {t(`handoff.${handoff.kind === "human_review" ? "review" : "contact"}`)}
                    </p>
                    <p className="mt-1">{handoff.message}</p>
                  </li>
                ))}
              </ul>
            </Section>
          ) : null}
          <CandidateNotes candidateId={candidate.id} notes={candidate.notes} />
          {candidate.timeline.length ? (
            <Section title={t("timelineTitle")}>
              <ol className="relative flex flex-col gap-3 border-s border-line ps-4">
                {candidate.timeline.map((item) => (
                  <li key={`${item.at}-${item.kind}`} className="relative text-sm">
                    <span
                      className="absolute -start-[1.32rem] top-2 size-2.5 rounded-full bg-flow"
                      aria-hidden
                    />
                    <p className="leading-7">{item.summary}</p>
                    <p className="text-xs text-muted">{formatShortDate(item.at, lang)}</p>
                  </li>
                ))}
              </ol>
            </Section>
          ) : null}
        </aside>
      </div>
    </div>
  );
}
