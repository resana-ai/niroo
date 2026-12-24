import type { components } from "./api/schema";
import { formatNumber, type Locale } from "./format";

type Schemas = components["schemas"];
export type Proposal = Schemas["StaffingProposal"];
export type StaffingReport = Schemas["StaffingReport"];
export type Budget = Schemas["StaffingBudget"];
export type StaffingRow = Schemas["StaffingRow"];
export type StaffingProject = {
  id: string;
  title: string;
  city: string;
  manager: string;
  seats: number;
  version: number;
  salary: number | null;
};

export const shifts = ["morning", "afternoon", "evening", "night", "rotating", "full_day"] as const;
export function shiftName(shift: Proposal["shift"], fa: boolean) {
  const names = {
    morning: ["Morning", "صبح"],
    afternoon: ["Afternoon", "بعدازظهر"],
    evening: ["Evening", "عصر"],
    night: ["Night", "شب"],
    rotating: ["Rotating", "چرخشی"],
    full_day: ["Full day", "تمام‌روز"],
  };
  return names[shift][fa ? 1 : 0];
}

export function workforceQuery(raw: Record<string, string | string[] | undefined>) {
  const param = (key: string) => (typeof raw[key] === "string" ? raw[key].trim() : "");
  const requested = param("mode");
  const mode: StaffingReport["mode"] =
    requested === "history" || requested === "pending" ? requested : "coverage";
  const day = param("as_of");
  const valid =
    /^[1-9]\d{3}-\d{2}-\d{2}$/.test(day) &&
    !Number.isNaN(Date.parse(day)) &&
    new Date(day).toISOString().startsWith(day);
  const n = Number(param("page"));
  const filters = {
    mode,
    page: Number.isInteger(n) && n >= 1 && n <= 100000 ? n : 1,
    as_of: valid && mode === "coverage" ? day : null,
    shift: shifts.find((item) => item === param("shift")) ?? null,
    branch: param("branch").slice(0, 100) || null,
    hire_id: /^[A-Za-z0-9_-]{1,40}$/.test(param("hire_id")) ? param("hire_id") : null,
  };
  return filters;
}

export type StaffingFilters = ReturnType<typeof workforceQuery>;

export function plansHref(filters: StaffingFilters, page: number) {
  const query = new URLSearchParams();
  for (const [k, v] of Object.entries({ ...filters, page })) {
    if (v != null) query.set(k, String(v));
  }
  return "/workforce?" + query.toString();
}

/** Rendering via rial / 10 can lose a tenth near the maximum safe annual total. */
export function exactToman(rial: number, locale: Locale) {
  if (!Number.isSafeInteger(rial) || rial < 0) return "—";
  const digit = rial % 10;
  const whole = formatNumber((rial - digit) / 10, locale);
  const tenth = digit ? (locale === "fa" ? "٫" : ".") + formatNumber(digit, locale) : "";
  return whole + tenth + (locale === "fa" ? " تومان" : " toman");
}
