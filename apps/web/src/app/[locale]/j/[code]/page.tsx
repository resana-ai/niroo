import { PlatformIcon } from "@resana/ui/platform-icon";
import { SectionTitle } from "@resana/ui/section-title";
import { PageTitle } from "@resana/ui/page-art";
import { Badge } from "@resana/ui/badge";
import {
  BadgeCheck,
  CalendarDays,
  ClipboardCheck,
  Clock,
  Gift,
  ListChecks,
  MapPin,
  ShieldAlert,
  Star,
  Wallet,
} from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { cache } from "react";
import { ApplyCard } from "@/components/apply-card";
import { PublicFrame } from "@/components/public-frame";
import { publicApi } from "@/lib/api/client";
import { ApiError, unwrap } from "@/lib/api/errors";
import { copy } from "@/lib/copy";

const CODE = /^[A-Za-z0-9_-]{3,40}$/;

const LIST_SIGNS = {
  duties: <ListChecks aria-hidden />,
  requirements: <ClipboardCheck aria-hidden />,
  nice_to_have: <Star aria-hidden />,
  benefits: <Gift aria-hidden />,
};

const load = cache(async (code: string) => {
  if (!CODE.test(code)) return null;
  try {
    return unwrap(
      await (await publicApi()).GET("/v1/public/jobs/{code}", { params: { path: { code } } }),
    );
  } catch (error) {
    if (error instanceof ApiError && (error.status === 404 || error.status === 410)) return null;
    throw error;
  }
});

export async function generateMetadata({
  params,
}: {
  params: Promise<{ code: string }>;
}): Promise<Metadata> {
  const { code } = await params;
  const job = await load(code);
  if (!job) return {};
  const description = [job.facts.business_name, job.facts.location, job.facts.days_hours]
    .filter(Boolean)
    .join(" · ");
  return {
    title: job.title,
    description,
    openGraph: { title: job.title, description, type: "website" },
    robots: { index: job.open, follow: false },
  };
}

export default async function JobPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string; code: string }>;
  searchParams: Promise<{ src?: string }>;
}) {
  const { locale, code } = await params;
  setRequestLocale(locale);
  const { src } = await searchParams;
  const job = await load(code);
  if (!job) notFound();
  const t = await getTranslations("job");
  const facts = job.facts;
  const chips = [
    { icon: MapPin, value: facts.location },
    { icon: Clock, value: facts.days_hours },
    { icon: Wallet, value: facts.salary },
    { icon: CalendarDays, value: facts.start },
  ].filter((chip) => chip.value);
  const lists = (
    [
      ["duties", facts.duties],
      ["requirements", facts.requirements],
      ["nice_to_have", facts.nice_to_have],
      ["benefits", facts.benefits],
    ] as const
  ).filter(([, items]) => items.length);
  const intro = lists.length ? job.body.split(/\n\s*\n/)[0]?.trim() || job.body : job.body;

  return (
    <PublicFrame report={job.code}>
      <article className="flex flex-col gap-6 pt-4">
        <header className="animate-rise">
          <p className="mb-2 flex flex-wrap items-center gap-2 text-sm font-semibold text-violet-700 dark:text-violet">
            {facts.business_name}
            {facts.employment_type ? <Badge tone="sky">{facts.employment_type}</Badge> : null}
            {facts.insurance ? <Badge tone="success">{t("insured")}</Badge> : null}
            {!job.open ? <Badge tone="neutral">{t("closedBadge")}</Badge> : null}
          </p>
          <PageTitle
            className="text-balance text-3xl font-bold leading-[1.4] tracking-tight sm:text-4xl"
            device="board"
          >
            {job.title}
          </PageTitle>
          <ul className="mt-4 flex flex-wrap gap-2">
            {chips.map(({ icon: Icon, value }) => (
              <li
                key={value}
                className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1.5 text-sm"
              >
                <Icon className="size-4 text-muted" aria-hidden />
                {value}
              </li>
            ))}
          </ul>
        </header>

        <ApplyCard
          code={src && CODE.test(src) ? src : job.code}
          open={job.open}
          bale={job.bale_url}
          telegram={job.telegram_url}
          logos={{
            bale: <PlatformIcon name="bale" size={28} />,
            telegram: <PlatformIcon name="telegram" size={28} />,
          }}
          text={(await copy()).job.apply}
        />

        <section className="rounded-card border border-line bg-surface p-5 leading-9 shadow-soft sm:p-6">
          <p className="whitespace-pre-line">{intro}</p>
        </section>

        {lists.length ? (
          <section className="grid gap-4 sm:grid-cols-2">
            {lists.map(([key, items]) => (
              <div key={key} className="rounded-card border border-line bg-surface p-5">
                <SectionTitle className="mb-2 font-bold" icon={LIST_SIGNS[key]}>
                  {t(`lists.${key}`)}
                </SectionTitle>
                <ul className="flex flex-col gap-1.5 text-sm leading-7">
                  {items.map((item) => (
                    <li key={item} className="flex gap-2">
                      <BadgeCheck
                        className="mt-1 size-4 shrink-0 text-success-700 dark:text-success"
                        aria-hidden
                      />
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </section>
        ) : null}

        <aside className="flex gap-3 rounded-card border border-copper/40 bg-copper/8 p-4 text-sm leading-7">
          <ShieldAlert
            className="mt-1 size-5 shrink-0 text-copper-700 dark:text-copper"
            aria-hidden
          />
          <div>
            <p className="font-bold">{t("safetyTitle")}</p>
            <p>{job.anti_fraud || t("safetyBody")}</p>
          </div>
        </aside>
      </article>
    </PublicFrame>
  );
}
