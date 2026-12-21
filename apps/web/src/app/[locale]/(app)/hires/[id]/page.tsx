import { Badge } from "@resana/ui/badge";
import { EmptyState } from "@resana/ui/empty-state";
import { ArrowLeft, Download, QrCode } from "lucide-react";
import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import { AlwaysOn } from "@/components/always-on";
import { BoardAd } from "@/components/board-ad";
import { CandidateQuestions } from "@/components/candidate-questions";
import { CopyButton } from "@/components/copy-button";
import { ExportButtons } from "@/components/export-buttons";
import { Funnel } from "@/components/funnel";
import { IntakeChat } from "@/components/intake-chat";
import { KadrExport } from "@/components/kadr-export";
import { KadrProgress } from "@/components/kadr-progress";
import { ManualBoard } from "@/components/manual-board";
import { ProjectManager } from "@/components/project-manager";
import { Section } from "@/components/page-header";
import { Editable } from "@/components/read-only";
import { RemoveAgain } from "@/components/remove-again";
import { ExtendHire } from "@/components/settings/extend-hire";
import { Settling } from "@/components/settling";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { env } from "@/lib/env";
import { formatNumber, formatShortDate, type Locale } from "@/lib/format";
import { currentRole } from "@/lib/membership";

function kadrOrigin(value?: string) {
  if (!value || !URL.canParse(value)) return null;
  const url = new URL(value);
  if (url.username || url.password || url.search || url.hash || url.pathname !== "/") return null;
  if (
    url.protocol === "https:" ||
    (url.protocol === "http:" && ["127.0.0.1", "localhost"].includes(url.hostname))
  )
    return url.origin;
  return null;
}

const DRAFT = new Set(["intake", "salary", "ad_draft"]);
const MOVING = new Set(["queued", "publishing", "removing"]);
const OPEN_TASKS = new Set(["queued", "claimed", "running", "attention"]);
const CTA: Record<string, string> = {
  ad_draft: "ad",
  awaiting_publish_approval: "ad",
  shortlist_ready: "shortlist",
  interviewing: "interviews",
  deciding: "candidates",
  collecting: "candidates",
  screening: "candidates",
};

export default async function HireOverview({
  params,
}: {
  params: Promise<{ locale: string; id: string }>;
}) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("hire");
  const steps = await getTranslations("nextStep");
  const lang = (await getLocale()) as Locale;
  const client = await api();
  const path = { params: { path: { hire_id: id } } };
  const hire = unwrap(await client.GET("/v1/hires/{hire_id}", path));
  const kadr = kadrOrigin(process.env.KADR_WEB_URL);
  const inKadr = kadr
    ? await client
        .GET("/v1/hires/{hire_id}/kadr-status", path)
        .then((result) => result.data ?? null)
        .catch(() => null)
    : null;
  const progress =
    kadr && inKadr?.connected && (inKadr.job_id || !inKadr.available) ? (
      <KadrProgress status={inKadr} origin={kadr} fa={locale === "fa"} />
    ) : null;
  const handoff =
    kadr &&
    !inKadr?.job_id &&
    !["completed", "cancelled"].includes(hire.state) &&
    (await currentRole()) === "owner" ? (
      <KadrExport key={hire.id} hireId={hire.id} origin={kadr} fa={locale === "fa"} />
    ) : null;
  const members =
    !["completed", "cancelled"].includes(hire.state) && (await currentRole()) === "owner"
      ? await client
          .GET("/v1/business/members")
          .then((result) => result.data ?? null)
          .catch(() => null)
      : null;
  const manager = members ? (
    <ProjectManager
      key={`${hire.id}-${hire.version}`}
      id={hire.id}
      version={hire.version}
      current={hire.manager ?? null}
      fa={locale === "fa"}
      choices={members
        .filter(
          (m) =>
            m.status === "active" &&
            m.display_name.trim() &&
            m.resana_user_id &&
            (m.role === "owner" || (m.role === "delegate" && m.powers.includes("project"))),
        )
        .map(({ id, display_name }) => ({ id, name: display_name }))}
    />
  ) : null;
  if (DRAFT.has(hire.state) || (hire.intake && hire.state === "awaiting_publish_approval")) {
    return (
      <Editable
        fallback={<EmptyState art="plane" title={t("draftTitle")} description={t("draftBody")} />}
      >
        {progress}
        {handoff}
        {manager}
        <IntakeChat hireId={hire.id} initial={hire.intake ?? null} />
      </Editable>
    );
  }
  const [summary, publications, questions, plan, companion] = await Promise.all([
    client.GET("/v1/hires/{hire_id}/summary", path).then(unwrap),
    client.GET("/v1/hires/{hire_id}/publications", path).then(unwrap),
    client.GET("/v1/hires/{hire_id}/candidate-questions", path).then(unwrap),
    client.GET("/v1/billing/plan").then((result) => result.data ?? null),
    env.companion
      ? client.GET("/v1/hires/{hire_id}/companion", path).then((result) => result.data?.tasks ?? [])
      : [],
  ]);
  const boards = new Map(
    publications.filter((p) => env.companion && p.mode === "companion").map((p) => [p.channel, p]),
  );
  const manual = new Map(
    publications.filter((p) => p.mode === "guided_manual").map((p) => [p.channel, p]),
  );
  const rows = [
    ...summary.channels,
    ...[...boards.values(), ...manual.values()]
      .filter((p) => !summary.channels.some((c) => c.channel === p.channel))
      .map((p) => ({
        channel: p.channel,
        mode: p.mode,
        status: p.status,
        clicks: 0,
        starts: 0,
        completions: 0,
      })),
  ];
  const owned = new Map(
    publications.filter((p) => p.mode === "own_channel").map((p) => [p.channel, p]),
  );
  const settling =
    [...boards.values()].some((p) => MOVING.has(p.status)) ||
    [...owned.values()].some((p) => p.status === "removing" && !p.error) ||
    companion.some((task) => OPEN_TASKS.has(task.status));
  const running = !["completed", "cancelled"].includes(hire.state);
  const target = CTA[hire.state];
  const links = publications.flatMap((p) => p.links ?? []);
  const web = links.find((l) => l.kind === "web") ?? links[0];
  return (
    <div className="grid gap-8 lg:grid-cols-[1.4fr_1fr]">
      <div className="flex flex-col gap-8">
        <div className="rounded-card bg-ink-950 p-5 text-white dark:bg-raised dark:ring-1 dark:ring-line">
          <p className="text-sm text-ink-400">{t("nextStep")}</p>
          <p className="mt-1 text-lg font-bold">{steps(hire.state)}</p>
          {target ? (
            <Link
              href={`/hires/${hire.id}/${target}`}
              className="mt-4 inline-flex h-10 items-center gap-2 rounded-control bg-white px-4 text-sm font-bold text-ink-950"
            >
              {t(`cta.${target}`)}
              <ArrowLeft className="size-4 ltr:rotate-180" aria-hidden />
            </Link>
          ) : null}
        </div>
        {progress}
        {handoff}
        {manager}
        <Section title={t("funnelTitle")} description={t("funnelBody")}>
          <div className="rounded-card border border-line bg-surface p-5">
            <Funnel funnel={summary.funnel} />
          </div>
        </Section>
        <Section title={t("channelsTitle")}>
          {settling ? <Settling /> : null}
          <ul className="flex flex-col divide-y divide-line overflow-hidden rounded-card border border-line bg-surface">
            {rows.map((channel) => {
              const board = boards.get(channel.channel);
              const kit = manual.get(channel.channel);
              const own = owned.get(channel.channel);
              const status = board?.status ?? kit?.status ?? own?.status ?? channel.status;
              const refused = own?.status === "removing" && own.error ? own : null;
              return (
                <li key={channel.channel} className="flex flex-wrap items-center gap-3 px-4 py-3">
                  <span className="font-semibold">
                    {t.has(`channels.${channel.channel}`)
                      ? t(`channels.${channel.channel}`)
                      : channel.channel}
                  </span>
                  {board ? <Badge tone="violet">{t("boards.automatic")}</Badge> : null}
                  <Badge
                    tone={
                      status === "published"
                        ? "success"
                        : status === "failed"
                          ? "danger"
                          : "neutral"
                    }
                  >
                    {t.has(`publication.${status}`) ? t(`publication.${status}`) : status}
                  </Badge>
                  <span className="ms-auto text-sm text-muted tabular-nums">
                    {t("channelStats", {
                      clicks: formatNumber(channel.clicks, lang),
                      starts: formatNumber(channel.starts, lang),
                      done: formatNumber(channel.completions, lang),
                    })}
                  </span>
                  {board ? (
                    <BoardAd hireId={hire.id} publication={board} tasks={companion} />
                  ) : null}
                  {kit ? (
                    <ManualBoard
                      hireId={hire.id}
                      publication={kit}
                      fa={locale === "fa"}
                      active={running && hire.state !== "paused"}
                    />
                  ) : null}
                  {refused ? (
                    <div className="flex w-full flex-wrap items-center gap-3 text-sm">
                      <p className="text-red-copper-700 dark:text-red-copper">{refused.error}</p>
                      <RemoveAgain hireId={hire.id} publicationId={refused.id} />
                    </div>
                  ) : null}
                </li>
              );
            })}
            {rows.length === 0 ? (
              <li className="px-4 py-6 text-center text-muted">{t("noChannels")}</li>
            ) : null}
          </ul>
        </Section>
        <CandidateQuestions hireId={hire.id} questions={questions} />
      </div>
      <aside className="flex flex-col gap-6">
        {web ? (
          <div className="rounded-card border border-line bg-surface p-5">
            <p className="font-bold">{t("shareTitle")}</p>
            <p className="mt-1 text-sm text-muted">{t("shareBody")}</p>
            <div className="mt-4 flex items-center gap-2 rounded-control bg-fg/5 p-2">
              <code className="latin min-w-0 flex-1 truncate px-2 text-sm">{web.url}</code>
              <CopyButton value={web.url} />
            </div>
            <div className="mt-4 grid grid-cols-2 gap-2">
              {(["a4", "a5"] as const).map((size) => (
                <a
                  key={size}
                  href={`/bff/v1/hires/${hire.id}/poster?size=${size}`}
                  target="_blank"
                  rel="noopener"
                  className="flex h-11 items-center justify-center gap-2 rounded-control border border-line text-sm font-semibold hover:bg-fg/5"
                >
                  <QrCode className="size-4" aria-hidden />
                  {t("poster", { size: size.toUpperCase() })}
                </a>
              ))}
            </div>
          </div>
        ) : null}
        <div className="rounded-card border border-line bg-surface p-5">
          <p className="font-bold">{t("timesTitle")}</p>
          <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
            <div>
              <dt className="text-muted">{t("publishedAt")}</dt>
              <dd className="font-semibold">{formatShortDate(hire.published_at, lang)}</dd>
            </div>
            <div>
              <dt className="text-muted">{t("expiresAt")}</dt>
              <dd className="font-semibold">{formatShortDate(hire.expires_at, lang)}</dd>
            </div>
            <div>
              <dt className="text-muted">{t("toPublish")}</dt>
              <dd className="font-semibold">
                {summary.time_to_publish_minutes === null ||
                summary.time_to_publish_minutes === undefined
                  ? "—"
                  : t("minutes", {
                      count: Math.round(summary.time_to_publish_minutes),
                    })}
              </dd>
            </div>
            <div>
              <dt className="text-muted">{t("toShortlist")}</dt>
              <dd className="font-semibold">
                {summary.time_to_shortlist_hours === null ||
                summary.time_to_shortlist_hours === undefined
                  ? "—"
                  : t("hours", {
                      count: Math.round(summary.time_to_shortlist_hours),
                    })}
              </dd>
            </div>
          </dl>
        </div>
        {running && plan ? (
          <Editable>
            {hire.expires_at && plan.prices.extension && (await currentRole()) === "owner" ? (
              <ExtendHire
                hireId={hire.id}
                expiresAt={hire.expires_at}
                price={plan.prices.extension.amount}
              />
            ) : null}
            <AlwaysOn
              hireId={hire.id}
              on={hire.always_on}
              version={hire.version}
              plus={plan.plan === "plus"}
            />
          </Editable>
        ) : null}
        <div className="rounded-card border border-line bg-surface p-5">
          <p className="mb-3 flex items-center gap-2 font-bold">
            <Download className="size-4" aria-hidden />
            {t("exportsTitle")}
          </p>
          <Editable>
            <ExportButtons hireId={hire.id} />
          </Editable>
        </div>
      </aside>
    </div>
  );
}
