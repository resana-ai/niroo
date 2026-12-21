import { PanelHeader } from "@/components/hiring-scene";
import { ProjectFilters } from "@/components/project-filters";
import { ReadCooldown } from "@/components/read-cooldown";
import { EmptyState } from "@resana/ui/empty-state";
import { ChevronLeft, ChevronRight, Plus } from "lucide-react";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { HireCard } from "@/components/hire-card";
import { PageHeader } from "@/components/page-header";
import { Editable } from "@/components/read-only";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { hiresHref, isFiltered, readFilters, VIEWS } from "@/lib/hire-filters";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("hireList");
  return { title: t("title") };
}

export default async function HiresPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const filters = readFilters(await searchParams);
  const t = await getTranslations("hireList");
  const result = await (
    await api()
  ).GET("/v1/hires", {
    params: {
      query: {
        state: filters.show === "active" ? "open" : filters.show,
        q: filters.q || null,
        city: filters.city || null,
        stage: filters.stage || null,
        capacity: filters.capacity || null,
        pending: filters.pending,
        sort: filters.sort,
        page: filters.page,
        limit: 24,
      },
    },
  });
  if (result.response.status === 429) {
    return (
      <ReadCooldown fa={locale === "fa"} retryAfter={result.response.headers.get("retry-after")} />
    );
  }
  const found = unwrap(result);
  const filtered = isFiltered(filters);
  return (
    <>
      <PanelHeader initial={0} review="niroo_hires">
        <PageHeader
          title={t("title")}
          description={t("description")}
          actions={
            <Editable>
              <Link
                href="/hires/new"
                className="inline-flex h-11 items-center gap-2 rounded-control bg-flow px-5 font-bold text-white"
              >
                <Plus className="size-5" aria-hidden />
                {t("new")}
              </Link>
            </Editable>
          }
        />
      </PanelHeader>
      <nav
        className="mb-6 flex gap-1 rounded-full bg-fg/5 p-1 text-sm font-semibold sm:w-fit"
        aria-label={t("filter")}
      >
        {VIEWS.map((key) => (
          <Link
            key={key}
            href={hiresHref({ ...filters, show: key, stage: "", page: 1 })}
            aria-current={filters.show === key ? "page" : undefined}
            className={`inline-flex flex-1 items-center justify-center rounded-full px-4 py-2 text-center transition max-sm:min-h-11 ${
              filters.show === key ? "bg-surface shadow-soft" : "text-muted hover:text-fg"
            }`}
          >
            {t(`filters.${key}`)}
          </Link>
        ))}
      </nav>
      {found.total || filtered ? (
        <ProjectFilters
          key={locale}
          locale={locale}
          filters={filters}
          total={found.total}
          cities={found.cities}
          citiesTruncated={found.cities_truncated}
        />
      ) : (
        <EmptyState
          art="plane"
          title={t("empty")}
          description={t("emptyBody")}
          action={
            <Editable>
              <Link
                href="/hires/new"
                className="inline-flex h-11 items-center gap-2 rounded-control bg-flow px-5 font-bold text-white"
              >
                <Plus className="size-5" aria-hidden />
                {t("new")}
              </Link>
            </Editable>
          }
        />
      )}
      {found.items.length ? (
        <ul className="grid gap-4 md:grid-cols-2">
          {found.items.map((hire) => (
            <li key={hire.id}>
              <HireCard hire={hire} />
            </li>
          ))}
        </ul>
      ) : null}
      {found.pages > 1 ? (
        <nav
          className="mt-6 flex flex-wrap items-center justify-center gap-4 text-sm"
          aria-label={t("pages")}
        >
          {found.page > 1 ? (
            <Link
              rel="prev"
              href={hiresHref({ ...filters, page: Math.min(found.page - 1, found.pages) })}
              className="inline-flex items-center gap-1 rounded-full border border-line px-4 py-2 font-semibold hover:bg-fg/5 max-sm:min-h-11"
            >
              <ChevronLeft className="size-4 rtl:rotate-180" aria-hidden />
              {t("previous")}
            </Link>
          ) : null}
          <span className="text-muted tabular-nums">
            {t("page", { page: found.page, pages: found.pages })}
          </span>
          {found.page < found.pages ? (
            <Link
              rel="next"
              href={hiresHref({ ...filters, page: found.page + 1 })}
              className="inline-flex items-center gap-1 rounded-full border border-line px-4 py-2 font-semibold hover:bg-fg/5 max-sm:min-h-11"
            >
              {t("next")}
              <ChevronRight className="size-4 rtl:rotate-180" aria-hidden />
            </Link>
          ) : null}
        </nav>
      ) : null}
    </>
  );
}
