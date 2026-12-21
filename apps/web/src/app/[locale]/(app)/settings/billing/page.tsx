import { Badge } from "@resana/ui/badge";
import { CircleAlert, Info } from "lucide-react";
import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import { CheckoutButton } from "@/components/settings/checkout-button";
import { Panel } from "@/components/settings/panel";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { formatNumber, formatShortDate, checkoutPrice, type Locale } from "@/lib/format";
import { ownerOnly } from "@/lib/membership";

const PRODUCTS = ["project", "plus"] as const;

export default async function BillingSettings({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ paid?: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  await ownerOnly(locale);
  const { paid } = await searchParams;
  const t = await getTranslations("settings.billing");
  const lang = (await getLocale()) as Locale;
  const plan = unwrap(await (await api()).GET("/v1/billing/plan"));
  const available =
    plan.usage.unused_paid_credits ??
    plan.credits.filter(
      (credit) =>
        credit.status === "available" && (credit.kind === "purchase" || credit.kind === "refund"),
    ).length;
  const trial = (plan.usage.unused_trial ?? 0) > 0;
  return (
    <div className="flex flex-col gap-6">
      {paid !== undefined ? (
        <p
          role="status"
          className={`flex flex-wrap items-center gap-2 rounded-card p-4 font-semibold ${paid === "1" ? "bg-fg/5 text-fg" : "bg-red-copper/10 text-red-copper-700 dark:text-red-copper"}`}
        >
          {paid === "1" ? (
            <Info className="size-5" aria-hidden />
          ) : (
            <CircleAlert className="size-5" aria-hidden />
          )}
          <span className="min-w-40 flex-1">{paid === "1" ? t("paid") : t("notPaid")}</span>
          <Link
            href="/settings/billing"
            prefetch={false}
            className="inline-flex min-h-11 items-center underline"
          >
            {t("refresh")}
          </Link>
        </p>
      ) : null}
      {(plan.usage.payments_to_review ?? 0) > 0 ? (
        <p role="status" className="rounded-card border border-line p-4 text-sm leading-7">
          {t("review")}
        </p>
      ) : null}
      <Panel title={t("title")} description={t("description")}>
        <dl className="grid gap-4 sm:grid-cols-3">
          <div className="rounded-control bg-fg/4 p-4">
            <dt className="text-sm text-muted">{t("plan")}</dt>
            <dd className="mt-1 text-xl font-bold">
              {t.has(`plans.${plan.plan}`) ? t(`plans.${plan.plan}`) : plan.plan}
            </dd>
          </div>
          <div className="rounded-control bg-fg/4 p-4">
            <dt className="text-sm text-muted">{t("activeProjects")}</dt>
            <dd className="mt-1 text-xl font-bold tabular-nums">
              {formatNumber(plan.active_projects, lang)} /{" "}
              {formatNumber(plan.concurrent_limit, lang)}
            </dd>
          </div>
          <div className="rounded-control bg-fg/4 p-4">
            <dt className="text-sm text-muted">{t("credits")}</dt>
            <dd className="mt-1 text-xl font-bold tabular-nums">{formatNumber(available, lang)}</dd>
          </div>
        </dl>
        {plan.plan === "plus" && available > 0 ? (
          <p className="mt-4 text-sm leading-7 text-muted">{t("banked")}</p>
        ) : null}
        {trial ? <p className="mt-4 text-sm leading-7 text-muted">{t("trial")}</p> : null}
        <p className="mt-4 text-xs text-muted">
          {t("usage", {
            sms: formatNumber(plan.usage.sms_today ?? 0, lang),
            voice: formatNumber(Math.ceil((plan.usage.asr_seconds_today ?? 0) / 60), lang),
          })}
        </p>
      </Panel>
      <div className="grid gap-4 md:grid-cols-2">
        {PRODUCTS.map((product) => (
          <div
            key={product}
            className={`flex flex-col gap-3 rounded-card p-5 shadow-soft ${product === "plus" ? "ring-flow" : "border border-line bg-surface"}`}
          >
            <p className="flex items-center justify-between gap-2 text-lg font-bold">
              {t(`products.${product}.title`)}
              {product === "plus" ? <Badge tone="flow">{t("best")}</Badge> : null}
            </p>
            <p className="text-2xl font-bold">
              {plan.prices[product]
                ? checkoutPrice(plan.prices[product].amount, lang)
                : t("noPrice")}
            </p>
            <p className="flex-1 text-sm leading-7 text-muted">{t(`products.${product}.body`)}</p>
            {plan.prices[product] ? <CheckoutButton product={product} /> : null}
          </div>
        ))}
      </div>
      {plan.credits.length ? (
        <Panel title={t("historyTitle")}>
          <ul className="flex flex-col divide-y divide-line text-sm">
            {plan.credits.map((credit) => (
              <li key={credit.id} className="flex flex-wrap items-center gap-3 py-3">
                <span className="font-semibold">
                  {t.has(`kinds.${credit.kind}`) ? t(`kinds.${credit.kind}`) : credit.kind}
                </span>
                <Badge
                  tone={
                    credit.status === "available"
                      ? "success"
                      : credit.status === "active"
                        ? "sky"
                        : "neutral"
                  }
                >
                  {credit.kind === "free" &&
                  credit.status === "available" &&
                  (plan.plan === "plus" || available > 0 || plan.active_projects > 0)
                    ? t("creditStatus.saved")
                    : t.has(`creditStatus.${credit.status}`)
                      ? t(`creditStatus.${credit.status}`)
                      : credit.status}
                </Badge>
                {credit.hire_id ? (
                  <Link href={`/hires/${credit.hire_id}`} className="text-accent hover:underline">
                    {t("forHire")}
                  </Link>
                ) : null}
                <span className="ms-auto text-xs text-muted">
                  {credit.expires_at
                    ? t("expires", { when: formatShortDate(credit.expires_at, lang) })
                    : formatShortDate(credit.created_at, lang)}
                </span>
              </li>
            ))}
          </ul>
        </Panel>
      ) : null}
    </div>
  );
}
