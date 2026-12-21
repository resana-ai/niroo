import { PanelHeader } from "@/components/hiring-scene";
import { Clock, MapPin, Wallet } from "lucide-react";
import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import type { ReactNode } from "react";
import { HireState } from "@/components/badges";
import { HireActions } from "@/components/hire-actions";
import { HireTabs } from "@/components/hire-tabs";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { formatRange, formatSchedule, type Locale } from "@/lib/format";
import { Editable } from "@/components/read-only";

export default async function HireLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string; id: string }>;
}) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("hire");
  const hire = unwrap(
    await (await api()).GET("/v1/hires/{hire_id}", { params: { path: { hire_id: id } } }),
  );
  const lang = (await getLocale()) as Locale;
  const where = [hire.city, hire.area].filter(Boolean).join(", ");
  const pay = hire.salary.negotiable
    ? t("negotiable")
    : formatRange(hire.salary.min, hire.salary.max, lang);
  return (
    <>
      <header className="mb-6 flex animate-rise flex-col gap-4">
        <PanelHeader
          compact
          initial={
            ["intake", "salary", "ad_draft", "awaiting_publish_approval"].includes(hire.state)
              ? 0
              : ["interviewing", "deciding", "completed"].includes(hire.state)
                ? 2
                : 1
          }
          review="niroo_hire"
          subject={hire.id}
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="min-w-0">
              <div className="mb-2 flex items-center gap-2">
                <HireState state={hire.state} />
                {hire.headcount > 1 ? (
                  <span className="text-sm text-muted">
                    {t("headcount", { count: hire.headcount })}
                  </span>
                ) : null}
              </div>
              <h1 className="text-2xl font-bold tracking-tight sm:text-3xl">
                <bdi>{hire.role_title || t("untitled")}</bdi>
              </h1>
              <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted">
                {where ? (
                  <span className="inline-flex items-center gap-1.5">
                    <MapPin className="size-4" aria-hidden />
                    {where}
                  </span>
                ) : null}
                {hire.schedule.label ? (
                  <span className="inline-flex items-center gap-1.5">
                    <Clock className="size-4" aria-hidden />
                    {formatSchedule(hire.schedule, lang)}
                  </span>
                ) : null}
                {hire.salary.min || hire.salary.negotiable ? (
                  <span className="inline-flex items-center gap-1.5">
                    <Wallet className="size-4" aria-hidden />
                    {pay}
                  </span>
                ) : null}
              </p>
            </div>
            <Editable>
              <HireActions hireId={hire.id} state={hire.state} collecting={hire.collecting} />
            </Editable>
          </div>
        </PanelHeader>
        <HireTabs hireId={hire.id} shortlistReady={hire.counts.shortlisted > 0} />
      </header>
      {children}
    </>
  );
}
