import { PanelHeader } from "@/components/hiring-scene";
import { Button } from "@resana/ui/button";
import { EmptyState } from "@resana/ui/empty-state";
import { Input } from "@resana/ui/field";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { ActivityList } from "@/components/activity-list";
import { PageHeader } from "@/components/page-header";
import { Link } from "@/i18n/navigation";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";

const SHOWN = 20;

export default async function ActivityPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ cursor?: string; hire?: string; find?: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const { cursor, hire, find } = await searchParams;
  const words = typeof find === "string" ? find.trim().slice(0, 100) : "";
  const t = await getTranslations("activity");
  const client = await api();
  const [page, hires, chosen] = await Promise.all([
    client
      .GET("/v1/activity", {
        params: { query: { cursor: cursor ?? null, hire_id: hire ?? null, limit: 40 } },
      })
      .then(unwrap),
    client
      .GET("/v1/hires", { params: { query: { limit: SHOWN, state: "all", q: words } } })
      .then(unwrap),
    hire
      ? client
          .GET("/v1/hires/{hire_id}", { params: { path: { hire_id: hire } } })
          .then(({ data }) => data ?? null)
      : null,
  ]);
  // the project in view stays in the row, also when the search did not find it
  const chips =
    chosen && !hires.items.some((item) => item.id === chosen.id)
      ? [chosen, ...hires.items]
      : hires.items;
  const more = hires.total > SHOWN || Boolean(words);
  const query = (extra: Record<string, string | undefined>) => {
    const params = new URLSearchParams(
      Object.entries({ hire, find: words || undefined, ...extra }).filter(
        (entry): entry is [string, string] => Boolean(entry[1]),
      ),
    );
    return params.size ? `/activity?${params.toString()}` : "/activity";
  };
  return (
    <>
      <PanelHeader compact initial={1} review="pipeline_insights">
        <PageHeader title={t("title")} description={t("description")} />
      </PanelHeader>
      {more ? (
        <form action="" role="search" className="mb-3 flex max-w-lg items-center gap-2">
          {hire ? <input type="hidden" name="hire" value={hire} /> : null}
          <Input
            type="search"
            name="find"
            defaultValue={words}
            maxLength={100}
            aria-label={t("findHire")}
            placeholder={t("findHire")}
          />
          <Button type="submit" variant="outline">
            {t("find")}
          </Button>
          <span role="status" className="whitespace-nowrap text-xs text-muted">
            {t("shownOf", { shown: hires.items.length, total: hires.total })}
          </span>
        </form>
      ) : null}
      {chips.length > 1 || more ? (
        <nav
          aria-label={t("filter")}
          className="scrollbar-none -mx-4 mb-5 flex gap-1.5 overflow-x-auto px-4 sm:mx-0 sm:px-0"
        >
          <Link
            href={words ? `/activity?find=${encodeURIComponent(words)}` : "/activity"}
            className={`whitespace-nowrap rounded-full border px-3 py-1 text-sm font-medium ${!hire ? "border-transparent bg-fg text-bg" : "border-line text-muted"}`}
          >
            {t("allHires")}
          </Link>
          {chips.map((item) => (
            <Link
              key={item.id}
              href={query({ hire: item.id })}
              className={`whitespace-nowrap rounded-full border px-3 py-1 text-sm font-medium ${hire === item.id ? "border-transparent bg-fg text-bg" : "border-line text-muted"}`}
            >
              {item.role_title || t("untitled")}
            </Link>
          ))}
        </nav>
      ) : null}
      {page.items.length ? (
        <div className="rounded-card border border-line bg-surface p-3 shadow-soft">
          <ActivityList items={page.items} />
        </div>
      ) : (
        <EmptyState art="calendar" title={t("empty")} description={t("emptyBody")} />
      )}
      {page.next_cursor ? (
        <div className="mt-5 flex justify-center">
          <Link
            href={query({ cursor: page.next_cursor })}
            className="rounded-full border border-line px-5 py-2 text-sm font-semibold hover:bg-fg/5"
          >
            {t("older")}
          </Link>
        </div>
      ) : null}
    </>
  );
}
