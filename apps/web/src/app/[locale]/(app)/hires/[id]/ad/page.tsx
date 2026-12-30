import { Badge } from "@resana/ui/badge";
import { ExternalLink, ListChecks, ShieldCheck, TriangleAlert } from "lucide-react";
import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import { AdEditor } from "@/components/ad-editor";
import { Section } from "@/components/page-header";
import { api } from "@/lib/api/client";
import { ApiError, unwrap } from "@/lib/api/errors";
import { formatShortDate, type Locale } from "@/lib/format";
import { payProblem } from "@/lib/toman";

export default async function AdPage({
  params,
}: {
  params: Promise<{ locale: string; id: string }>;
}) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("ad");
  const lang = (await getLocale()) as Locale;
  const client = await api();
  const path = { params: { path: { hire_id: id } } };
  let ad;
  try {
    ad = unwrap(await client.GET("/v1/hires/{hire_id}/ad", path));
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) {
      return (
        <p className="rounded-card border border-dashed border-line p-10 text-center text-muted">
          {t("notYet")}
        </p>
      );
    }
    throw error;
  }
  const versions = unwrap(await client.GET("/v1/hires/{hire_id}/ad/versions", path));
  const facts = ad.fact_sheet as Record<string, unknown>;
  const text = (key: string) =>
    typeof facts[key] === "string" && facts[key] ? (facts[key] as string) : null;
  const employment = text("employment_type");
  const toman = (key: string) => Math.trunc(Number(facts[key] ?? 0) / 10);
  const payWarning = payProblem(toman("salary_min_rial"), toman("salary_max_rial"));
  const factRows = (
    [
      ["days_hours", text("days_hours")],
      ["salary_text", facts.show_salary === false ? t("facts.salaryHidden") : text("salary_text")],
      ["location", [text("city"), text("area")].filter(Boolean).join(", ") || null],
      [
        "employment_type",
        employment
          ? t.has(`employment.${employment}`)
            ? t(`employment.${employment}`)
            : employment
          : null,
      ],
      [
        "insurance",
        facts.insurance === true
          ? t("facts.insured")
          : facts.insurance === false
            ? t("facts.uninsured")
            : null,
      ],
      ["start", text("start")],
    ] as [string, string | null][]
  ).filter((row): row is [string, string] => Boolean(row[1]));
  const extra = Array.isArray(facts.extra)
    ? (facts.extra as { question: string; answer: string }[])
    : [];
  const lists = (["duties", "requirements", "nice_to_have", "benefits"] as const)
    .map((key) => [key, Array.isArray(facts[key]) ? (facts[key] as string[]) : []] as const)
    .filter(([, items]) => items.length);
  return (
    <div className="grid grid-cols-1 gap-8 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      <div className="flex min-w-0 flex-col gap-6 [overflow-wrap:anywhere]">
        <AdEditor
          hireId={id}
          variants={ad.variants as Record<string, { title: string; body: string }>}
          status={ad.status}
          version={ad.version}
          pendingAction={ad.pending_action_id ?? null}
        />
        <Section title={t("questionsTitle")} description={t("questionsBody")}>
          <ol className="flex flex-col gap-2">
            {ad.screening_questions.map((question, index) => (
              <li
                key={question.key}
                className="flex gap-3 rounded-card border border-line bg-surface p-4"
              >
                <span className="grid size-7 shrink-0 place-items-center rounded-full bg-fg/6 text-sm font-bold">
                  {(index + 1).toLocaleString("en")}
                </span>
                <div className="min-w-0">
                  <p className="font-medium leading-7">{question.text}</p>
                  <p className="mt-1 flex flex-wrap gap-1.5">
                    <Badge tone="neutral">{t(`types.${question.type}`)}</Badge>
                    {(question.options ?? []).map((option) => (
                      <Badge key={option} tone="sky">
                        {option}
                      </Badge>
                    ))}
                  </p>
                </div>
              </li>
            ))}
          </ol>
        </Section>
      </div>
      <aside className="flex min-w-0 flex-col gap-6 [overflow-wrap:anywhere]">
        <div className="rounded-card border border-line bg-surface p-5">
          <p className="mb-3 flex items-center gap-2 font-bold">
            <ListChecks className="size-4" aria-hidden />
            {t("factsTitle")}
          </p>
          <dl className="flex flex-col gap-2.5 text-sm">
            {factRows.map(([key, value]) => (
              <div key={key}>
                <dt className="text-muted">{t(`facts.${key}`)}</dt>
                <dd className="font-medium">{String(value)}</dd>
              </div>
            ))}
            {payWarning ? (
              <p className="flex items-start gap-2 font-medium">
                <TriangleAlert className="mt-0.5 size-4 shrink-0" aria-hidden />
                {t(`payWarning.${payWarning}`)}
              </p>
            ) : null}
            {extra.map((item) => (
              <div key={item.question}>
                <dt className="text-muted">{item.question}</dt>
                <dd className="font-medium">{item.answer}</dd>
              </div>
            ))}
            {lists.map(([key, items]) => (
              <div key={key}>
                <dt className="text-muted">{t(`facts.${key}`)}</dt>
                <dd>
                  <ul className="mt-1 list-inside list-disc marker:text-violet">
                    {items.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </dd>
              </div>
            ))}
          </dl>
        </div>
        <div className="flex items-start gap-3 rounded-card border border-success/30 bg-success/5 p-4 text-sm">
          <ShieldCheck
            className="mt-0.5 size-5 shrink-0 text-success-700 dark:text-success"
            aria-hidden
          />
          <p className="leading-7">
            {ad.checks.bias_flags.length || ad.checks.abuse_risk === "high"
              ? t("checksWarn")
              : t("checksOk")}
          </p>
        </div>
        {ad.public_url ? (
          <a
            href={ad.public_url}
            target="_blank"
            rel="noopener"
            className="flex h-11 items-center justify-center gap-2 rounded-control border border-line font-semibold hover:bg-fg/5"
          >
            <ExternalLink className="size-4" aria-hidden />
            {t("openPublic")}
          </a>
        ) : null}
        <Section title={t("versionsTitle")}>
          <ol className="flex flex-col gap-2">
            {versions.map((version) => (
              <li
                key={version.id}
                className="flex items-center gap-3 rounded-control bg-fg/4 px-3 py-2 text-sm"
              >
                <span className="font-bold tabular-nums">v{version.version}</span>
                <Badge
                  tone={
                    version.status === "approved"
                      ? "success"
                      : version.status === "draft"
                        ? "copper"
                        : "neutral"
                  }
                >
                  {t.has(`status.${version.status}`)
                    ? t(`status.${version.status}`)
                    : version.status}
                </Badge>
                <span className="min-w-0 flex-1 truncate text-muted">
                  {version.change_note ?? ""}
                </span>
                <span className="text-xs text-muted">
                  {formatShortDate(version.created_at, lang)}
                </span>
              </li>
            ))}
          </ol>
        </Section>
      </aside>
    </div>
  );
}
