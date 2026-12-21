import { EmptyState } from "@resana/ui/empty-state";
import { Columns3, Lightbulb } from "lucide-react";
import { getLocale, getTranslations, setRequestLocale } from "next-intl/server";
import { BuildShortlist, ShortlistBoard } from "@/components/shortlist-board";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { formatDateTime, formatNumber, type Locale } from "@/lib/format";

export default async function ShortlistPage({
  params,
}: {
  params: Promise<{ locale: string; id: string }>;
}) {
  const { locale, id } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("shortlist");
  const lang = (await getLocale()) as Locale;
  const path = { params: { path: { hire_id: id } } };
  const client = await api();
  const [shortlist, rejections, hire] = await Promise.all([
    client.GET("/v1/hires/{hire_id}/shortlist", path).then(unwrap),
    client.GET("/v1/hires/{hire_id}/rejections/preview", path).then(unwrap),
    client.GET("/v1/hires/{hire_id}", path).then(unwrap),
  ]);
  const closed = hire.state === "completed" || hire.state === "cancelled";

  if (!shortlist.items.length) {
    return (
      <div className="flex flex-col gap-5">
        <EmptyState
          art="people"
          title={shortlist.insufficient ? t("insufficientTitle") : t("notYetTitle")}
          description={
            shortlist.ready_at
              ? t("readyAt", {
                  when: formatDateTime(shortlist.ready_at, lang),
                  count: formatNumber(shortlist.screened_count, lang),
                })
              : t("notYetBody", { count: formatNumber(shortlist.screened_count, lang) })
          }
          action={
            shortlist.screened_count > 0 ? (
              <BuildShortlist hireId={id} count={shortlist.screened_count} />
            ) : undefined
          }
        />
        {shortlist.suggestions?.length ? (
          <section className="rounded-card border border-line bg-surface p-5">
            <p className="mb-3 flex items-center gap-2 font-bold">
              <Lightbulb className="size-5 text-copper-700 dark:text-copper" aria-hidden />
              {t("suggestionsTitle")}
            </p>
            <ul className="flex flex-col gap-2 text-sm leading-7">
              {shortlist.suggestions.map((suggestion) => (
                <li key={suggestion} className="flex gap-2">
                  <span className="mt-2.5 size-1.5 shrink-0 rounded-full bg-copper" aria-hidden />
                  {suggestion}
                </li>
              ))}
            </ul>
          </section>
        ) : null}
      </div>
    );
  }

  const top = shortlist.items.slice(0, 3);
  const compare = new URLSearchParams(top.map((item) => ["c", item.candidate_id]));
  return (
    <div className="flex flex-col gap-4">
      {top.length > 1 ? (
        <Link
          href={`/hires/${id}/compare?${compare.toString()}`}
          className="inline-flex h-10 w-fit items-center gap-2 self-end rounded-control border border-line bg-surface px-4 text-sm font-semibold shadow-soft hover:bg-raised"
        >
          <Columns3 className="size-4" aria-hidden />
          {t("compare", { count: top.length })}
        </Link>
      ) : null}
      {closed ? <p className="text-sm text-muted">{t("closed")}</p> : null}
      <ShortlistBoard
        hireId={id}
        shortlist={shortlist}
        rejections={rejections.items}
        generated={shortlist.generated_at ? formatDateTime(shortlist.generated_at, lang) : null}
        closed={closed}
      />
    </div>
  );
}
