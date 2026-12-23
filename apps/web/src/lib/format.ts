import type { components } from "@/lib/api/schema";

export type Locale = "en" | "fa";

const dates = (locale: Locale) =>
  locale === "fa" ? "fa-IR-u-ca-persian-nu-arabext" : "en-GB-u-ca-gregory";
const numbers = (locale: Locale) => (locale === "fa" ? "fa-IR" : "en-US");
const TEHRAN = "Asia/Tehran";

export function formatNumber(value: number, locale: Locale, digits = 0): string {
  return new Intl.NumberFormat(numbers(locale), { maximumFractionDigits: digits }).format(value);
}

export function formatPercent(value: number, locale: Locale): string {
  return new Intl.NumberFormat(numbers(locale), {
    style: "percent",
    maximumFractionDigits: 0,
  }).format(value / 100);
}

export function checkoutPrice(rial: number, locale: Locale): string {
  const amount = formatNumber(rial / 10, locale, 1);
  return locale === "fa" ? `${amount} تومان` : `${amount} toman`;
}

export function formatToman(rial: number | null | undefined, locale: Locale): string {
  if (rial === null || rial === undefined) return "—";
  const toman = Math.round(rial / 10);
  if (toman >= 1_000_000) {
    const millions = toman / 1_000_000;
    const amount = formatNumber(millions, locale, millions % 1 === 0 ? 0 : 1);
    return locale === "fa" ? `${amount} میلیون تومان` : `${amount}M toman`;
  }
  return locale === "fa"
    ? `${formatNumber(toman, locale)} تومان`
    : `${formatNumber(toman, locale)} toman`;
}

export function formatRange(
  min: number | null | undefined,
  max: number | null | undefined,
  locale: Locale,
): string {
  if (!min && !max) return "—";
  if (min && max && min !== max) {
    const low = formatToman(min, locale);
    const high = formatToman(max, locale);
    if (locale === "fa") return `${low} تا ${high}`;
    return low.endsWith("M toman") && high.endsWith("M toman")
      ? `${low.replace(/M toman$/, "")}–${high}`
      : `${low} – ${high}`;
  }
  return formatToman(min ?? max, locale);
}

const weekdays = ["شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه"] as const;

export function formatHours(start: string, end: string, locale: Locale): string {
  if (locale === "en") return `${start}–${end}`;
  // A dash can visually reverse the interval inside an RTL paragraph.
  return `${start} تا ${end}`.replace(/[0-9]/g, (digit) => "۰۱۲۳۴۵۶۷۸۹".charAt(Number(digit)));
}

export function formatSchedule(
  schedule: components["schemas"]["ScheduleOut"],
  locale: Locale,
): string {
  if (locale === "en") return schedule.label;
  const parts: string[] = [];
  const days = [...new Set(schedule.days)].sort((a, b) => a - b);
  const names = days.map((day) => weekdays[day]);
  if (names.length > 0) {
    const consecutive = days.every((day, index) => index === 0 || day === days[index - 1]! + 1);
    if (days.length >= 3 && consecutive) parts.push(`${names[0]} تا ${names.at(-1)}`);
    else parts.push(new Intl.ListFormat("fa").format(names.filter((day) => day !== undefined)));
  }
  if (schedule.start && schedule.end) parts.push(formatHours(schedule.start, schedule.end, locale));
  else if (schedule.shift === "morning") parts.push("شیفت صبح");
  else if (schedule.shift === "evening") parts.push("شیفت عصر");
  else if (schedule.shift === "night") parts.push("شیفت شب");
  if (schedule.employment_type === "full_time") parts.push("تمام‌وقت");
  if (schedule.employment_type === "part_time") parts.push("پاره‌وقت");
  return parts.join("، ") || schedule.label;
}

export function formatDate(
  value: string | Date | null | undefined,
  locale: Locale,
  withYear = false,
): string {
  if (!value) return "—";
  const parts = new Intl.DateTimeFormat(dates(locale), {
    timeZone: TEHRAN,
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  }).formatToParts(new Date(value));
  const part = (type: Intl.DateTimeFormatPartTypes) =>
    parts.find((item) => item.type === type)?.value ?? "";
  const date = `${part("day")} ${part("month")}${withYear ? ` ${part("year")}` : ""}`;
  return locale === "fa" ? `${part("weekday")}، ${date}` : `${part("weekday")}, ${date}`;
}

export function formatShortDate(value: string | Date | null | undefined, locale: Locale): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat(dates(locale), {
    timeZone: TEHRAN,
    day: "numeric",
    month: "short",
  }).format(new Date(value));
}

export function formatTime(value: string | Date | null | undefined, locale: Locale): string {
  if (!value) return "—";
  return new Intl.DateTimeFormat(dates(locale), {
    timeZone: TEHRAN,
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

export function formatDateTime(value: string | Date | null | undefined, locale: Locale): string {
  if (!value) return "—";
  return `${formatDate(value, locale)} · ${formatTime(value, locale)}`;
}

export function relativeTime(
  value: string | Date | null | undefined,
  locale: Locale,
  now = Date.now(),
): string {
  if (!value) return "—";
  const seconds = Math.round((new Date(value).getTime() - now) / 1000);
  const rtf = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
  const units: [Intl.RelativeTimeFormatUnit, number][] = [
    ["day", 86_400],
    ["hour", 3_600],
    ["minute", 60],
  ];
  for (const [unit, size] of units) {
    if (Math.abs(seconds) >= size) return rtf.format(Math.round(seconds / size), unit);
  }
  return rtf.format(seconds, "second");
}

export function toLatinDigits(value: string): string {
  return value
    .replace(/[۰-۹]/g, (d) => String("۰۱۲۳۴۵۶۷۸۹".indexOf(d)))
    .replace(/[٠-٩]/g, (d) => String("٠١٢٣٤٥٦٧٨٩".indexOf(d)));
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("");
}
