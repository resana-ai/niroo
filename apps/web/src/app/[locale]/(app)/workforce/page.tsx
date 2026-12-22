import { getLocale, setRequestLocale } from "next-intl/server";
import { PanelHeader } from "@/components/hiring-scene";
import { PageHeader } from "@/components/page-header";
import { Workforce, BudgetBuilder } from "@/components/workforce";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { everyPage } from "@/lib/pages";
import { workforceQuery } from "@/lib/workforce";
import { formatNumber } from "@/lib/format";

export async function generateMetadata() {
  return { title: (await getLocale()) === "fa" ? "برنامه‌ریزی نیرو" : "Workforce planning" };
}

export default async function WorkforcePage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const fa = locale === "fa";
  const t = (en: string, ir: string) => (fa ? ir : en);
  const raw = await searchParams;
  const editing = raw.mode === "new";
  const filters = workforceQuery(raw);
  const client = await api();
  const response = await client.GET("/v1/workforce", { params: { query: filters } });
  if (response.response.status === 403)
    return (
      <>
        <PageHeader
          title={t("Workforce planning", "برنامه‌ریزی نیرو")}
          description={t(
            "Ask the owner for project management access to review staffing budgets.",
            "برای بررسی بودجه از صاحب کسب‌وکار دسترسی مدیریت پروژه بگیرید.",
          )}
        />
        <Link className="underline" href="/hires">
          {t("Back to hires", "بازگشت به پروژه‌ها")}
        </Link>
      </>
    );
  const report = unwrap(response);
  const projects = editing
    ? await everyPage((cursor) =>
        client
          .GET("/v1/hires", { params: { query: { state: "open", limit: 100, cursor } } })
          .then(unwrap),
      )
    : [];
  const active = editing ? "new" : report.mode;
  const tabs = [
    ["coverage", t("Staffing", "ظرفیت")],
    [
      "pending",
      t("Pending", "در انتظار") + " · " + formatNumber(report.pending_count, fa ? "fa" : "en"),
    ],
    ["history", t("History", "سابقه")],
    ["new", t("New budget", "بودجه جدید")],
  ] as const;
  return (
    <>
      <PanelHeader compact initial={1}>
        <PageHeader
          device={false}
          title={t("Workforce planning", "برنامه‌ریزی نیرو")}
          description={t(
            "See which shifts still need people and review their staffing costs.",
            "کمبود نیرو در هر شیفت و هزینه تأمین آن را بررسی کنید.",
          )}
        />
      </PanelHeader>
      <nav
        aria-label={t("Staffing views", "نماهای برنامه‌ریزی")}
        className="mb-6 grid min-w-0 grid-cols-2 gap-1 rounded-control border border-line p-1 text-sm sm:flex"
      >
        {tabs.map(([tab, label]) => (
          <Link
            key={tab}
            href={"/workforce?mode=" + tab}
            aria-current={tab === active ? "page" : undefined}
            className="inline-flex min-h-11 items-center justify-center rounded-control px-3 font-medium hover:bg-fg/5 aria-[current]:bg-fg aria-[current]:text-bg"
          >
            {label}
          </Link>
        ))}
      </nav>
      {editing ? (
        <BudgetBuilder
          fa={fa}
          approver={report.approver_name}
          today={report.today}
          branches={report.branches}
          selected={filters.hire_id}
          projects={projects.map((p) => ({
            id: p.id,
            title: p.role_title,
            city: p.city ?? "",
            manager: p.manager?.name ?? "",
            seats: p.headcount,
            version: p.version,
            salary: p.salary.min ?? null,
          }))}
        />
      ) : (
        <Workforce fa={fa} report={report} filters={filters} key={JSON.stringify(filters)} />
      )}
    </>
  );
}
