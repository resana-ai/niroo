import { canPlan, staffingPending } from "@/lib/membership";
import { formatNumber } from "@/lib/format";
import { PanelHeader } from "@/components/hiring-scene";
import { EmptyState } from "@resana/ui/empty-state";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ApprovalCard } from "@/components/approval-card";
import { PageHeader } from "@/components/page-header";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";

export default async function ApprovalsPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ view?: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const { view } = await searchParams;
  const history = view === "history";
  const t = await getTranslations("approvals");
  const budgets = await staffingPending();
  const fa = locale === "fa";
  const budgetLabel = fa ? "تأیید بودجه نیرو" : "Review staffing budgets";
  const items = unwrap(
    await (
      await api()
    ).GET("/v1/approvals", {
      params: {
        query: { status: history ? "approved,executed,rejected,expired,superseded" : "pending" },
      },
    }),
  );
  const tabs = [
    { key: "pending", href: "/approvals", active: !history },
    { key: "history", href: "/approvals?view=history", active: history },
  ];
  return (
    <>
      <PanelHeader compact initial={1} review="niroo_hires">
        <PageHeader
          title={t("title")}
          description={t("description")}
          actions={
            !budgets && (await canPlan()) ? (
              <Link
                className="inline-flex min-h-11 items-center rounded-control border border-line px-4 text-sm font-medium"
                href="/workforce?mode=pending"
              >
                {budgetLabel}
              </Link>
            ) : undefined
          }
        />
      </PanelHeader>
      <nav aria-label={t("views")} className="mb-6 inline-flex rounded-control bg-fg/5 p-1">
        {tabs.map((tab) => (
          <Link
            key={tab.key}
            href={tab.href}
            aria-current={tab.active ? "page" : undefined}
            className={`rounded-[0.6rem] px-4 py-1.5 text-sm font-semibold ${tab.active ? "bg-surface shadow-soft" : "text-muted hover:text-fg"}`}
          >
            {t(`tabs.${tab.key}`)}
          </Link>
        ))}
      </nav>
      {!history && budgets > 0 ? (
        <Link
          className="mb-5 flex min-h-14 items-center justify-between gap-3 rounded-card border border-line bg-surface px-4 py-3 font-semibold hover:bg-fg/5"
          href="/workforce?mode=pending"
        >
          <span>{budgetLabel}</span>
          <span className="rounded-full bg-fg px-3 py-1 text-bg">
            {formatNumber(budgets, fa ? "fa" : "en")}
          </span>
        </Link>
      ) : null}
      {items.length ? (
        <div className="grid gap-4 lg:grid-cols-2">
          {items.map((approval) => (
            <ApprovalCard key={approval.id} approval={approval} />
          ))}
        </div>
      ) : budgets && !history ? null : (
        <EmptyState
          art="inbox"
          title={history ? t("emptyHistory") : t("empty")}
          description={history ? t("emptyHistoryBody") : t("emptyBody")}
        />
      )}
    </>
  );
}
