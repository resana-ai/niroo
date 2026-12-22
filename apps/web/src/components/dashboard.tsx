import { copilotEndpoint } from "@/lib/copilot-launcher";
import { CopilotLauncher } from "@/components/copilot-launcher";
import { WorkPlan } from "@/components/work-plan";
import { projectPlan } from "@/lib/work-plan";
import { canPlan, staffingPending } from "@/lib/membership";
import { PayrollPlanner } from "@/components/payroll-planner";
import { PanelHeader } from "@/components/hiring-scene";
import { AiInsight } from "@resana/ui/ai";
import { EmptyState } from "@resana/ui/empty-state";
import { ArrowLeft, CalendarDays, Plus, Table2 } from "lucide-react";
import { getLocale, getNow, getTranslations } from "next-intl/server";
import { ActivityList } from "@/components/activity-list";
import { ApprovalCard } from "@/components/approval-card";
import { HireCard } from "@/components/hire-card";
import { PageHeader, Section } from "@/components/page-header";
import { Editable } from "@/components/read-only";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { everyPage } from "@/lib/pages";
import { getSession } from "@/lib/auth";
import { formatDate, formatTime, formatNumber, type Locale } from "@/lib/format";

const CLOSED = new Set(["completed", "cancelled"]);
const HONORIFIC = /^(?:mr|mrs|ms|miss|dr|agha|aghaye|khanom|khanum)\.?$/i;

function greetingName(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length > 1 && HONORIFIC.test(parts[0] ?? "")) return parts.slice(0, 2).join(" ");
  return parts[0] ?? "";
}

async function load() {
  const client = await api();
  const [open, closed, approvals, activity, interviews, glance, business] = await Promise.all([
    everyPage((cursor) =>
      client
        .GET("/v1/hires", { params: { query: { limit: 100, state: "open", cursor } } })
        .then(unwrap),
    ),
    client.GET("/v1/hires", { params: { query: { limit: 1, state: "closed" } } }).then(unwrap),
    client.GET("/v1/approvals").then(unwrap),
    client.GET("/v1/activity", { params: { query: { limit: 6 } } }).then(unwrap),
    client
      .GET("/v1/interviews", { params: { query: { from: new Date().toISOString() } } })
      .then(unwrap),
    client.GET("/v1/insights", { params: { query: { days: 30 } } }).then(unwrap),
    copilotEndpoint(process.env.RESANA_HIRE_COPILOT_URL ?? process.env.RESANA_COPILOT_URL)
      ? client
          .GET("/v1/business")
          .then((r) => r.data)
          .catch(() => undefined)
      : undefined,
  ]);
  const hires = { items: [...open, ...closed.items] };
  return { hires, approvals, activity, interviews, glance, business };
}

export async function Dashboard() {
  const t = await getTranslations("dashboard");
  const locale = (await getLocale()) as Locale;
  const session = await getSession();
  const { hires, approvals, activity, interviews, glance, business } = await load();
  const org =
    business &&
    business.id === session?.business &&
    "resana_org_id" in business &&
    typeof business.resana_org_id === "string"
      ? business.resana_org_id
      : null;
  const active = hires.items.filter((h) => !CLOSED.has(h.state));
  const waiting = approvals.filter((a) => a.status === "pending");
  const budgets = await staffingPending();
  const upcoming = interviews
    .filter((i) => i.starts_at && !["cancelled", "completed", "no_show"].includes(i.status))
    .sort((a, b) => (a.starts_at ?? "").localeCompare(b.starts_at ?? ""))
    .slice(0, 4);
  const firstName = greetingName(session?.name ?? "");
  const lastClosed = hires.items.find((h) => CLOSED.has(h.state));
  const numbers = [
    ["applied", glance.funnel.applied],
    ["screened", glance.funnel.screened],
    ["strong", glance.bands.strong],
    ["hired", glance.funnel.hired],
  ] as const;
  return (
    <>
      <PanelHeader>
        <PageHeader
          title={firstName ? t("greeting", { name: firstName }) : t("greetingAnon")}
          description={
            waiting.length + budgets
              ? t("waitingSummary", { count: waiting.length + budgets })
              : t("calm")
          }
          actions={
            <div className="flex flex-wrap items-center gap-3">
              {process.env.RESANA_DISCOVERY_URL && (
                <a
                  href={process.env.RESANA_DISCOVERY_URL}
                  className="rounded-control px-3 py-2 text-sm font-medium underline-offset-4 hover:underline focus-visible:outline-2"
                >
                  {t("marketSearch")}
                </a>
              )}
              <Editable>
                <Link
                  href="/hires/new"
                  className="inline-flex h-10 items-center gap-2 rounded-control bg-flow px-5 font-semibold text-white transition hover:brightness-110"
                >
                  <Plus className="size-5" aria-hidden />
                  {t("newHire")}
                </Link>
              </Editable>
            </div>
          }
        />
      </PanelHeader>
      <CopilotLauncher
        dashboard
        persian={locale === "fa"}
        base={copilotEndpoint(
          process.env.RESANA_HIRE_COPILOT_URL ?? process.env.RESANA_COPILOT_URL,
        )}
        org={org}
        items={active.map((h) => ({
          value: h.id,
          label: [h.role_title || t("newHire"), h.city, h.manager?.name]
            .filter(Boolean)
            .join(" · "),
        }))}
      />
      {hires.items.length ? (
        <section className="glance" aria-labelledby="period-heading">
          <div>
            <h2 id="period-heading">
              <Table2
                aria-hidden
                className="me-2 inline-block size-4 shrink-0 align-[-0.15em] text-muted"
              />
              {t("glanceTitle")}
            </h2>
            <Link href="/insights">{t("glanceLink")}</Link>
          </div>
          <dl>
            {numbers.map(([key, value]) => (
              <div key={key}>
                <dt>{t(`glance.${key}`)}</dt>
                <dd>{value.toLocaleString("en")}</dd>
              </div>
            ))}
          </dl>
        </section>
      ) : null}
      <WorkPlan
        heading={["Hiring priorities", "اولویت‌های استخدام"]}
        context={[
          "Active hires in this dashboard. Check pending approvals, decisions, shortlists and projects ending within 72 hours.",
          "از پروژه‌های فعال همین صفحه: چیزهایی که منتظر تأیید یا تصمیم شماست و پروژه‌هایی که تا ۷۲ ساعت دیگر تمام می‌شوند.",
        ]}
        persian={false}
        items={projectPlan(active, (await getNow()).getTime())}
      />
      <div className="niroo-overview">
        <div>
          {budgets > 0 ? (
            <Link
              className="mb-5 flex min-h-14 items-center justify-between gap-3 rounded-card border border-line p-4 font-semibold"
              href="/workforce?mode=pending"
            >
              <span>{locale === "fa" ? "تأیید بودجه نیرو" : "Review staffing budgets"}</span>
              <span>{formatNumber(budgets, locale)}</span>
            </Link>
          ) : null}
          {waiting.length ? (
            <Section
              title={t("waitingTitle")}
              actions={
                <Link
                  href="/approvals"
                  className="text-sm font-semibold text-accent hover:underline"
                >
                  {t("seeAll")}
                </Link>
              }
            >
              <div className="hire-list">
                {waiting.slice(0, 4).map((approval) => (
                  <ApprovalCard key={approval.id} approval={approval} />
                ))}
              </div>
            </Section>
          ) : null}

          <Section
            title={t("activeTitle")}
            actions={
              <Link href="/hires" className="text-sm font-semibold text-accent hover:underline">
                {t("allHires")}
              </Link>
            }
          >
            {active.length ? (
              <div className="hire-list">
                {active.slice(0, 100).map((hire) => (
                  <HireCard key={hire.id} hire={hire} />
                ))}
              </div>
            ) : (
              <EmptyState
                art="inbox"
                title={lastClosed ? t("quietTitle") : t("emptyTitle")}
                description={
                  lastClosed
                    ? t("quietBody", { role: lastClosed.role_title || t("newHire") })
                    : t("emptyBody")
                }
                action={
                  <Editable>
                    <Link
                      href="/hires/new"
                      className="inline-flex h-11 items-center gap-2 rounded-control bg-flow px-5 font-bold text-white"
                    >
                      {t("newHire")}
                      <ArrowLeft className="size-4 ltr:rotate-180" aria-hidden />
                    </Link>
                  </Editable>
                }
              />
            )}
          </Section>
          <Section title={t("activityTitle")}>
            {activity.items.length ? (
              <div className="border-t border-line py-2">
                <ActivityList items={activity.items} />
              </div>
            ) : (
              <p className="border-t border-line py-4 text-sm text-muted">{t("noActivity")}</p>
            )}
          </Section>
          <Section title={t("interviewsTitle")}>
            {upcoming.length ? (
              <ul className="flex flex-col gap-2">
                {upcoming.map((interview) => (
                  <li key={interview.id}>
                    <Link
                      href={`/candidates/${interview.candidate_id}`}
                      className="flex items-center gap-3 rounded-card border border-line bg-surface p-3 hover:bg-raised"
                    >
                      <span className="grid size-12 shrink-0 place-items-center rounded-control bg-violet/12 text-violet-700 dark:text-violet">
                        <CalendarDays className="size-5" aria-hidden />
                      </span>
                      <span className="min-w-0">
                        <span className="block truncate font-semibold">
                          {interview.display_name}
                        </span>
                        <span className="block text-sm text-muted">
                          {formatDate(interview.starts_at, locale)} ·{" "}
                          {formatTime(interview.starts_at, locale)}
                        </span>
                      </span>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="border-t border-line py-4 text-sm text-muted">{t("noInterviews")}</p>
            )}
          </Section>
        </div>
        <div>
          <Editable>
            <PayrollPlanner
              canPlan={await canPlan()}
              fa={locale === "fa"}
              roles={active.map(
                ({ id, role_title, city, manager, salary, headcount, hired_count }) => ({
                  id,
                  role_title,
                  manager: manager ?? null,
                  city,
                  salary,
                  headcount,
                  hired_count,
                }),
              )}
            />
          </Editable>
          {hires.items.length ? (
            <AiInsight
              endpoint="/bff/v1/ai"
              product="niroo"
              surface="home"
              task="suggest"
              locale={locale}
              heading="Hiring summary"
              instruction="This is a small-business owner's hiring at a glance. Say in plain words where it stands and what they should do next, most important first. Counts only; never judge a person."
              context={{
                hires_in_progress: active.length,
                waiting_for_your_approval: waiting.length,
                interviews_coming_up: upcoming.length,
                last_30_days: {
                  applied: glance.funnel.applied,
                  screened: glance.funnel.screened,
                  strong_candidates: glance.bands.strong,
                  hired: glance.funnel.hired,
                },
                roles: active.slice(0, 6).map((hire) => ({
                  role: hire.role_title,
                  stage: hire.state,
                  candidates: hire.counts.candidates,
                })),
              }}
            />
          ) : null}
        </div>
      </div>
    </>
  );
}
