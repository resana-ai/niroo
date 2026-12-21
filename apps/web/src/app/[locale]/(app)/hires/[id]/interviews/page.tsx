import { EmptyState } from "@resana/ui/empty-state";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { Section } from "@/components/page-header";
import { InterviewCard } from "@/components/interview-card";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";

const OPEN = new Set(["proposed", "scheduled", "confirmed"]);

async function load(hireId: string) {
  const interviews = unwrap(
    await (await api()).GET("/v1/interviews", { params: { query: { hire_id: hireId } } }),
  );
  return { interviews, now: Date.now() };
}

export default async function InterviewsPage({
  params,
}: {
  params: Promise<{ locale: string; id: string }>;
}) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("interviews");
  const { interviews, now } = await load(id);
  const time = (value: string | null) =>
    value ? new Date(value).getTime() : Number.MAX_SAFE_INTEGER;
  const upcoming = interviews
    .filter((item) => OPEN.has(item.status))
    .sort((a, b) => time(a.starts_at) - time(b.starts_at));
  const past = interviews
    .filter((item) => !OPEN.has(item.status))
    .sort((a, b) => time(b.starts_at) - time(a.starts_at));

  if (!interviews.length) {
    return (
      <EmptyState
        art="plane"
        title={t("emptyTitle")}
        description={t("emptyBody")}
        action={
          <Link
            href={`/hires/${id}/shortlist`}
            className="text-sm font-semibold text-accent underline"
          >
            {t("toShortlist")}
          </Link>
        }
      />
    );
  }

  return (
    <div className="flex flex-col gap-8">
      <Section title={t("upcoming")} description={t("upcomingBody")}>
        {upcoming.length ? (
          <ul className="grid gap-3 md:grid-cols-2">
            {upcoming.map((interview) => (
              <InterviewCard key={interview.id} interview={interview} now={now} />
            ))}
          </ul>
        ) : (
          <p className="rounded-card border border-dashed border-line p-6 text-center text-sm text-muted">
            {t("noUpcoming")}
          </p>
        )}
      </Section>
      {past.length ? (
        <Section title={t("past")}>
          <ul className="grid gap-3 md:grid-cols-2">
            {past.map((interview) => (
              <InterviewCard key={interview.id} interview={interview} now={now} />
            ))}
          </ul>
        </Section>
      ) : null}
    </div>
  );
}
