import { Avatar } from "@resana/ui/avatar";
import { EmptyState } from "@resana/ui/empty-state";
import { SectionTitle } from "@resana/ui/section-title";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { VERDICT } from "@/components/assessment-panel";
import { Band, CandidateStatus } from "@/components/badges";
import { ScoreRing } from "@/components/score-ring";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import type { CandidateDetail } from "@/lib/api/types";

const ID = /^cand_[A-Za-z0-9]{10,40}$/;

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("compare");
  return { title: t("title") };
}

function label(candidates: CandidateDetail[], key: string, criterion: string): string {
  for (const candidate of candidates) {
    const asked = candidate.answers.find((answer) => answer.question_id === key)?.question;
    if (asked) return asked.replace(/^\(\d+ of \d+\)\s*/, "");
  }
  const words = criterion.replace(/[:_]+/g, " ").trim();
  return words.charAt(0).toUpperCase() + words.slice(1);
}

function rows(candidates: CandidateDetail[]) {
  const seen = new Map<string, { key: string; criterion: string; weight: number }>();
  for (const candidate of candidates) {
    for (const c of candidate.assessment?.criteria ?? []) {
      const known = seen.get(c.question_key);
      if (!known || c.weight > known.weight) {
        seen.set(c.question_key, {
          key: c.question_key,
          criterion: label(candidates, c.question_key, c.criterion),
          weight: c.weight,
        });
      }
    }
  }
  return [...seen.values()].sort((a, b) => b.weight - a.weight);
}

export default async function ComparePage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string; id: string }>;
  searchParams: Promise<{ c?: string | string[] }>;
}) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("compare");
  const verdicts = await getTranslations("candidate.assessment.verdicts");
  const asked = [(await searchParams).c ?? []].flat().filter((c) => ID.test(c));
  const ids = [...new Set(asked)].slice(0, 3);
  const client = await api();
  const found = await Promise.all(
    ids.map((candidate_id) =>
      client.GET("/v1/candidates/{candidate_id}", { params: { path: { candidate_id } } }),
    ),
  );
  const candidates = found
    .map((result) => result.data)
    .filter((c): c is CandidateDetail => Boolean(c && c.hire_id === id));
  if (candidates.length < 2) {
    return (
      <EmptyState
        art="plane"
        title={t("pickTitle")}
        description={t("pickBody")}
        action={
          <Link
            href={`/hires/${id}/shortlist`}
            className="inline-flex h-11 items-center rounded-control bg-flow px-5 font-bold text-white"
          >
            {t("toShortlist")}
          </Link>
        }
      />
    );
  }
  const criteria = rows(candidates);
  return (
    <section className="flex flex-col gap-4">
      <div>
        <SectionTitle className="text-lg font-bold">{t("title")}</SectionTitle>
        <p className="text-sm text-muted">{t("description")}</p>
      </div>
      <div className="min-w-0 overflow-x-auto">
        <table
          aria-label={t("title")}
          className="candidate-comparison w-full min-w-[40rem] border-separate border-spacing-0 overflow-hidden rounded-card border border-line bg-surface text-sm shadow-soft"
        >
          <thead>
            <tr>
              <th
                scope="col"
                className="w-44 border-b border-line p-4 text-start font-medium text-muted"
              >
                {t("criterion")}
              </th>
              {candidates.map((candidate) => (
                <th
                  key={candidate.id}
                  scope="col"
                  className="border-b border-s border-line p-4 text-start align-top font-normal"
                >
                  <div className="flex items-center gap-3">
                    <Avatar name={candidate.display_name} size={40} />
                    <div className="min-w-0">
                      <p className="font-bold">{candidate.display_name}</p>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        <CandidateStatus status={candidate.status} />
                        <Band band={candidate.band} />
                      </div>
                    </div>
                    {candidate.assessment ? (
                      <span className="ms-auto">
                        <ScoreRing
                          score={candidate.assessment.match_score}
                          label={t("match")}
                          size={48}
                        />
                      </span>
                    ) : null}
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {criteria.map((row) => (
              <tr key={row.key}>
                <th
                  scope="row"
                  className="border-b border-line p-4 text-start align-top font-semibold"
                >
                  {row.criterion}
                </th>
                {candidates.map((candidate) => {
                  const found = candidate.assessment?.criteria.find(
                    (c) => c.question_key === row.key,
                  );
                  const verdict =
                    VERDICT[(found?.verdict ?? "unknown") as keyof typeof VERDICT] ??
                    VERDICT.unknown;
                  const Icon = verdict.icon;
                  return (
                    <td key={candidate.id} className="border-b border-s border-line p-4 align-top">
                      <strong className="candidate-name" aria-hidden="true">
                        <bdi>{candidate.display_name}</bdi>
                      </strong>
                      <p className="flex items-center gap-1.5 font-semibold">
                        <Icon className={`size-4 shrink-0 ${verdict.className}`} aria-hidden />
                        {verdicts(found?.verdict ?? "unknown")}
                      </p>
                      {found?.evidence ? (
                        <p className="mt-1 leading-6 text-muted">“{found.evidence}”</p>
                      ) : null}
                    </td>
                  );
                })}
              </tr>
            ))}
            <tr>
              <td className="p-4" />
              {candidates.map((candidate) => (
                <td key={candidate.id} className="border-s border-line p-4">
                  <Link
                    href={`/candidates/${candidate.id}`}
                    className="inline-flex min-h-11 items-center font-semibold text-accent hover:underline"
                  >
                    {t("open", { name: candidate.display_name })}
                  </Link>
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  );
}
