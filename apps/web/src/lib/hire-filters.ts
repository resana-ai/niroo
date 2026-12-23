export const VIEWS = ["active", "closed", "all"] as const;
export const STAGES = [
  "intake",
  "salary",
  "ad_draft",
  "awaiting_publish_approval",
  "published",
  "collecting",
  "screening",
  "shortlist_ready",
  "interviewing",
  "deciding",
  "paused",
  "completed",
  "cancelled",
] as const;
export const CAPACITIES = ["vacant", "multiple", "no_applicants"] as const;
export const SORTS = ["newest", "oldest", "role", "closing"] as const;
const CLOSED: readonly string[] = ["completed", "cancelled"];

export type View = (typeof VIEWS)[number];
export type HireFilters = {
  show: View;
  q: string;
  city: string;
  stage: (typeof STAGES)[number] | "";
  capacity: (typeof CAPACITIES)[number] | "";
  pending: boolean;
  sort: (typeof SORTS)[number];
  page: number;
};
type Query = Record<string, string | string[] | undefined>;

const one = (value: string | string[] | undefined) =>
  ((Array.isArray(value) ? value[0] : value) ?? "").trim();
const known = <T extends string>(list: readonly T[], value: string) =>
  list.find((item) => item === value);

export function stagesOf(view: View) {
  return STAGES.filter((s) => view === "all" || CLOSED.includes(s) === (view === "closed"));
}

/** What the address asks for. Anything unknown in it is ignored. */
export function readFilters(query: Query): HireFilters {
  const show = known(VIEWS, one(query.show)) ?? "active";
  const page = Number(one(query.page));
  return {
    show,
    q: one(query.q).slice(0, 80),
    city: one(query.city).slice(0, 80),
    stage: known(stagesOf(show), one(query.stage)) ?? "",
    capacity: known(CAPACITIES, one(query.capacity)) ?? "",
    pending: one(query.pending) === "1",
    sort: known(SORTS, one(query.sort)) ?? "newest",
    page: Number.isInteger(page) && page > 0 && page <= 100_000 ? page : 1,
  };
}

export function hiresHref(filters: HireFilters): string {
  const query = new URLSearchParams();
  if (filters.show !== "active") query.set("show", filters.show);
  if (filters.q) query.set("q", filters.q);
  if (filters.city) query.set("city", filters.city);
  if (filters.stage) query.set("stage", filters.stage);
  if (filters.capacity) query.set("capacity", filters.capacity);
  if (filters.pending) query.set("pending", "1");
  if (filters.sort !== "newest") query.set("sort", filters.sort);
  if (filters.page > 1) query.set("page", String(filters.page));
  return query.size ? `/hires?${query.toString()}` : "/hires";
}

export function clearedFilters(filters: HireFilters): HireFilters {
  return { ...readFilters({}), show: filters.show };
}

export function isFiltered(f: HireFilters): boolean {
  return Boolean(f.q || f.city || f.stage || f.capacity || f.pending);
}
