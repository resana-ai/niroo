import { EmptyState } from "@resana/ui/empty-state";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { AddCandidate } from "@/components/add-candidate";
import { CandidateFilters } from "@/components/candidate-filters";
import { CandidateRow } from "@/components/candidate-row";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { Editable } from "@/components/read-only";

const GROUPS: Record<string, string> = {
  active: "new,screening",
  screened: "screened",
  shortlisted: "shortlisted",
  interview: "interview_scheduled,interviewed",
  hired: "hired",
  closed: "rejected,withdrawn",
};

function pick(value: string | string[] | undefined): string | undefined {
  return Array.isArray(value) ? value[0] : value || undefined;
}

export default async function CandidatesPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string; id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  const query = await searchParams;
  const t = await getTranslations("candidates");
  const groupKey = pick(query.group);
  const group = groupKey && Object.hasOwn(GROUPS, groupKey) ? groupKey : undefined;
  const band = ["strong", "possible", "weak"].find((key) => key === pick(query.band));
  const q = pick(query.q)?.trim().slice(0, 80);
  const cursor = pick(query.cursor);
  const client = await api();
  const read = (cursor?: string) =>
    client.GET("/v1/hires/{hire_id}/candidates", {
      params: {
        path: { hire_id: id },
        query: {
          status: group ? (GROUPS[group] ?? null) : null,
          band: band ?? null,
          q: q ?? null,
          cursor: cursor ?? null,
          limit: 30,
        },
      },
    });
  const initial = await read(cursor);
  const expired = Boolean(cursor && initial.response.status === 422);
  const page = unwrap(expired ? await read() : initial);
  const filtered = Boolean(group || band || q);
  const firstQuery = new URLSearchParams();
  if (q) firstQuery.set("q", q);
  if (group) firstQuery.set("group", group);
  if (band) firstQuery.set("band", band);
  const first = `/hires/${id}/candidates${firstQuery.size ? "?" + firstQuery.toString() : ""}`;
  const nextQuery = new URLSearchParams(firstQuery);
  if (page.next_cursor) nextQuery.set("cursor", page.next_cursor);
  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        <CandidateFilters group={group ?? null} band={band ?? null} q={q ?? ""} />
        <Editable>
          <AddCandidate hireId={id} />
        </Editable>
      </div>
      {expired ? (
        <p role="status" className="text-sm leading-6 text-muted">
          {t("expiredPage")}
        </p>
      ) : null}
      {page.items.length ? (
        <ul className="flex flex-col divide-y divide-line overflow-hidden rounded-card border border-line bg-surface shadow-soft">
          {page.items.map((candidate, index) => (
            <CandidateRow key={candidate.id} candidate={candidate} index={index} />
          ))}
        </ul>
      ) : (
        <EmptyState
          art="people"
          title={filtered ? t("emptyFiltered") : t("empty")}
          description={filtered ? t("emptyFilteredBody") : t("emptyBody")}
          action={
            filtered ? (
              <Link
                href={`/hires/${id}/candidates`}
                className="inline-flex items-center text-sm font-semibold text-accent underline max-sm:min-h-11"
              >
                {t("clearFilters")}
              </Link>
            ) : undefined
          }
        />
      )}
      {(cursor && !expired) || page.next_cursor ? (
        <nav
          className="flex flex-wrap items-center justify-center gap-3"
          aria-label={t("resultPages")}
        >
          {cursor && !expired ? (
            <Link
              href={first}
              className="inline-flex items-center rounded-full border border-line px-5 py-2.5 text-sm font-semibold hover:bg-fg/5 max-sm:min-h-11"
            >
              {t("first")}
            </Link>
          ) : null}
          {page.next_cursor ? (
            <Link
              href={`/hires/${id}/candidates?${nextQuery.toString()}`}
              className="inline-flex items-center rounded-full border border-line px-5 py-2 text-sm font-semibold hover:bg-fg/5 max-sm:min-h-11"
            >
              {t("more")}
            </Link>
          ) : null}
        </nav>
      ) : null}
    </div>
  );
}
