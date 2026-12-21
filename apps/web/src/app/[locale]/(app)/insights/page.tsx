import { PanelHeader } from "@/components/hiring-scene";
import { AiExplain } from "@resana/ui/ai";
import { EmptyState } from "@resana/ui/empty-state";
import type { Metadata } from "next";
import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import { ApplicationsChart } from "@/components/insights/applications-chart";
import {
  Card,
  Funnel,
  PeriodFilter,
  Quality,
  SourcesTable,
  StatTile,
} from "@/components/insights/panels";
import { PageHeader } from "@/components/page-header";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { formatPercent, formatShortDate, type Locale } from "@/lib/format";

const PERIODS = [30, 90, 365] as const;

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("insights");
  return { title: t("title") };
}

export default async function InsightsPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ days?: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const lang = (await getLocale()) as Locale;
  const t = await getTranslations("insights");
  const channels = await getTranslations("hire.channels");
  const asked = Number((await searchParams).days);
  const days = PERIODS.find((p) => p === asked) ?? 90;
  const data = unwrap(await (await api()).GET("/v1/insights", { params: { query: { days } } }));
  const share = (part: number, whole: number) =>
    whole ? formatPercent((part / whole) * 100, lang) : t("none");
  const duration = (hours: number | null) =>
    hours === null
      ? t("notYet")
      : hours < 1
        ? t("underHour")
        : hours < 48
          ? t("hours", { count: Math.round(hours) })
          : t("days", { count: Math.round(hours / 24) });
  const { funnel, bands, interviews, hires } = data;
  const finished = bands.strong + bands.possible + bands.weak;
  const header = (
    <PanelHeader compact initial={2} review="pipeline_insights">
      <PageHeader
        eyebrow={t("eyebrow")}
        title={t("title")}
        description={t("description")}
        actions={
          <PeriodFilter
            label={t("period")}
            value={days}
            options={PERIODS.map((p) => ({ days: p, label: t(`periods.${p}`) }))}
          />
        }
      />
    </PanelHeader>
  );
  if (!funnel.applied && !hires.active && !hires.filled && !hires.drafts) {
    return (
      <>
        {header}
        <EmptyState art="chart" title={t("emptyTitle")} description={t("emptyBody")} />
      </>
    );
  }
  return (
    <>
      {header}
      <div className="flex flex-col gap-6">
        <AiExplain
          endpoint="/bff/v1/ai"
          product="niroo"
          surface="insights"
          locale={lang}
          title={t("title")}
          instruction="Explain these hiring numbers to a small-business owner in plain words: where applicants drop out, how strong they are, and what to do next. Counts only."
          context={{
            period_days: days,
            funnel,
            screening_bands: bands,
            interviews,
            hires,
            median_hours_to_shortlist: data.median_hours_to_shortlist,
          }}
        />
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <StatTile label={t("kpi.applied")} value={funnel.applied.toLocaleString("en")} />
          <StatTile
            label={t("kpi.screened")}
            value={funnel.screened.toLocaleString("en")}
            hint={t("kpi.ofApplied", { share: share(funnel.screened, funnel.applied) })}
          />
          <StatTile
            label={t("kpi.shortlist")}
            value={duration(data.median_hours_to_shortlist)}
            hint={t("kpi.shortlistHint")}
          />
          <StatTile
            label={t("kpi.showRate")}
            value={
              interviews.show_rate === null
                ? t("notYet")
                : formatPercent(interviews.show_rate * 100, lang)
            }
            hint={t("kpi.showRateHint", {
              held: interviews.held,
              total: interviews.held + interviews.no_show,
            })}
          />
        </div>
        <Card title={t("overTime.title")} description={t(`overTime.bucket${data.bucket_days}`)}>
          <ApplicationsChart
            title={t("overTime.title")}
            columns={data.series.map((bucket) => ({
              label: formatShortDate(bucket.start, lang),
              applied: bucket.applied,
              screened: bucket.screened,
            }))}
            tooltip={data.series.map((bucket) =>
              t("overTime.tooltip", { applied: bucket.applied, screened: bucket.screened }),
            )}
            table={t("overTime.table")}
            heads={[t("overTime.starting"), t("kpi.applied"), t("kpi.screened")]}
          />
        </Card>
        <div className="grid gap-6 lg:grid-cols-2">
          <Card title={t("funnel.title")} description={t("funnel.description")}>
            <Funnel
              label={t("funnel.title")}
              stages={(["applied", "screened", "shortlisted", "interviewed", "hired"] as const).map(
                (key) => ({
                  key,
                  label: t(`funnel.${key}`),
                  value: funnel[key],
                  share: key === "applied" ? "" : share(funnel[key], funnel.applied),
                }),
              )}
            />
          </Card>
          <Card title={t("quality.title")} description={t("quality.description")}>
            <Quality
              label={t("quality.title")}
              empty={t("quality.empty")}
              bands={(["strong", "possible", "weak"] as const).map((key) => ({
                key,
                label: t(`quality.${key}`),
                value: bands[key],
                share: share(bands[key], finished),
              }))}
            />
            <dl className="mt-2 grid grid-cols-3 gap-3 border-t border-line pt-4 text-sm sm:grid-cols-5">
              {(["active", "drafts", "filled", "unfilled", "cancelled"] as const).map((key) => (
                <div key={key}>
                  <dt className="text-muted">{t(`hires.${key}`)}</dt>
                  <dd className="text-lg font-bold">{hires[key]}</dd>
                </div>
              ))}
            </dl>
          </Card>
        </div>
        <Card title={t("sources.title")} description={t("sources.description")}>
          <SourcesTable
            empty={t("sources.empty")}
            heads={[
              t("sources.source"),
              t("kpi.applied"),
              t("sources.finished"),
              t("sources.strong"),
              t("sources.hired"),
            ]}
            rows={data.sources.map((source) => ({
              key: source.source,
              name: channels.has(source.source) ? channels(source.source) : source.source,
              applied: source.applied,
              screened: source.screened,
              strong: source.strong,
              hired: source.hired,
            }))}
          />
        </Card>
        {data.median_days_to_hire !== null ? (
          <p className="text-sm text-muted">
            {data.median_days_to_hire < 1
              ? t("timeToHireFast")
              : t("timeToHire", { count: Math.round(data.median_days_to_hire) })}
          </p>
        ) : null}
      </div>
    </>
  );
}
