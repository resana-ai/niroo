"use client";

import { ListFilter, RotateCcw, Search } from "lucide-react";
import { useEffect, useId, useState, useTransition } from "react";
import { useRouter } from "@/i18n/navigation";
import {
  clearedFilters,
  hiresHref,
  isFiltered,
  stagesOf,
  type HireFilters,
} from "@/lib/hire-filters";

const states: Record<string, string> = {
  intake: "سؤال‌های اول",
  salary: "تعیین حقوق",
  ad_draft: "پیش‌نویس آگهی",
  awaiting_publish_approval: "در انتظار تأیید انتشار",
  published: "منتشر شده",
  paused: "متوقف شده",
  collecting: "دریافت درخواست‌ها",
  screening: "گفت‌وگو با کاندیدها",
  shortlist_ready: "فهرست کوتاه آماده است",
  interviewing: "مصاحبه",
  deciding: "تصمیم‌گیری",
  completed: "تکمیل شده",
  cancelled: "لغو شده",
};

export function ProjectFilters({
  filters,
  total,
  cities,
  citiesTruncated = false,
  locale = "en",
}: {
  filters: HireFilters;
  total: number;
  cities: string[];
  citiesTruncated?: boolean;
  locale?: string;
}) {
  const router = useRouter();
  const cityOptions = useId();
  const [cityClear, resetCity] = useState(0);
  const [fa, switchLocale] = useState(locale === "fa");
  const [text, setText] = useState(filters.q);
  const [asked, setAsked] = useState(filters.q);
  const [sent, setSent] = useState(filters.q);
  const [pending, start] = useTransition();
  const t = (en: string, ir: string) => (fa ? ir : en);
  const count = (n: number) => n.toLocaleString(fa ? "fa" : "en");

  // the address changed by a link or by going back: the box follows, typing is left alone
  if (asked !== filters.q) {
    setAsked(filters.q);
    if (sent !== filters.q) setText(filters.q);
  }

  function go(next: Partial<HireFilters>) {
    setSent(text.trim());
    start(() =>
      router.replace(hiresHref({ ...filters, q: text.trim(), page: 1, ...next }), {
        scroll: false,
      }),
    );
  }

  function clear() {
    resetCity((value) => value + 1);
    setText("");
    setSent("");
    start(() => router.replace(hiresHref(clearedFilters(filters)), { scroll: false }));
  }

  useEffect(() => {
    if (text.trim() === filters.q || text.trim() === sent) return;
    const timer = window.setTimeout(() => go({ q: text.trim() }), 350);
    return () => window.clearTimeout(timer);
  });

  const field =
    "min-w-0 min-h-11 w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-fg";
  const label = "grid min-w-0 gap-1 text-xs text-muted";
  const known = cities.includes(filters.city) || !filters.city ? cities : [filters.city, ...cities];
  return (
    <section
      className="mb-5 border-y border-line py-4"
      lang={fa ? "fa" : "en"}
      dir={fa ? "rtl" : "ltr"}
      aria-label={t("Project filters", "فیلتر پروژه‌ها")}
      aria-busy={pending}
    >
      <div className="mb-3 flex flex-wrap items-center gap-3 text-sm">
        <ListFilter size={17} strokeWidth={1.6} aria-hidden />
        <strong>{t("Filter projects", "فیلتر پروژه‌ها")}</strong>
        <button
          type="button"
          lang={fa ? "en" : "fa"}
          aria-label={fa ? "English" : "فارسی"}
          className="ms-auto min-h-11 px-2 underline underline-offset-4 sm:min-h-10"
          onClick={() => switchLocale(!fa)}
        >
          <span dir="ltr">{fa ? "EN" : "FA"}</span>
        </button>
        <button
          type="button"
          className="flex min-h-11 items-center gap-2 rounded-lg border border-line px-3 py-2 sm:min-h-10"
          onClick={clear}
        >
          <RotateCcw size={15} aria-hidden />
          {t("Clear all", "پاک کردن همه")}
        </button>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <label className={label}>
          {t("Role, place or manager", "عنوان شغل، محل یا مدیر")}
          <span className="relative block">
            <Search
              className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2"
              aria-hidden
            />
            <input
              className={`${field} ps-9`}
              type="search"
              dir="auto"
              maxLength={80}
              value={text}
              onChange={(e) => setText(e.target.value)}
            />
          </span>
        </label>
        {citiesTruncated ? (
          <form
            key={JSON.stringify([filters.city, cityClear])}
            className="grid min-w-0 gap-1"
            onSubmit={(event) => {
              event.preventDefault();
              go({ city: String(new FormData(event.currentTarget).get("city") ?? "").trim() });
            }}
          >
            <label htmlFor={cityOptions} className="text-xs text-muted">
              {t("City", "شهر")}
            </label>
            <div className="flex min-w-0 items-center gap-1">
              <input
                className={field}
                id={cityOptions}
                list={cityOptions + "-options"}
                defaultValue={filters.city}
                dir="auto"
                maxLength={80}
                name="city"
                placeholder={t("Type any city", "نام شهر را بنویسید")}
              />
              <datalist id={cityOptions + "-options"}>
                {known.map((city) => (
                  <option key={city} value={city} />
                ))}
              </datalist>
              <button
                type="submit"
                className="min-h-11 rounded-lg border border-line px-3 text-sm"
                aria-label={t("Apply city", "اعمال شهر")}
              >
                {t("Apply", "اعمال")}
              </button>
            </div>
            <p className="text-xs text-muted">
              {t(
                "Enter the full city name if it isn't listed.",
                "اگر شهر در فهرست نیست، نام کامل آن را بنویسید.",
              )}
            </p>
          </form>
        ) : (
          <label className={label}>
            {t("City", "شهر")}
            <select
              className={field}
              value={filters.city}
              onChange={(e) => go({ city: e.target.value })}
            >
              <option value="">{t("Any", "همه")}</option>
              {known.map((city) => (
                <option value={city} key={city}>
                  {city}
                </option>
              ))}
            </select>
          </label>
        )}
        <label className={label}>
          {t("Hiring stage", "مرحله استخدام")}
          <select
            className={field}
            value={filters.stage}
            onChange={(e) => go({ stage: e.target.value as HireFilters["stage"] })}
          >
            <option value="">{t("Any", "همه")}</option>
            {stagesOf(filters.show).map((stage) => (
              <option value={stage} key={stage}>
                {fa ? states[stage] : stage.replaceAll("_", " ")}
              </option>
            ))}
          </select>
        </label>
        <label className={label}>
          {t("Capacity", "ظرفیت")}
          <select
            className={field}
            value={filters.capacity}
            onChange={(e) => go({ capacity: e.target.value as HireFilters["capacity"] })}
          >
            <option value="">{t("Any", "همه")}</option>
            <option value="vacant">{t("Open positions", "جای خالی")}</option>
            <option value="multiple">{t("2+ open positions", "حداقل دو جای خالی")}</option>
            <option value="no_applicants">{t("No applicants", "بدون کاندید")}</option>
          </select>
        </label>
        <label className={label}>
          {t("Order", "ترتیب")}
          <select
            className={field}
            value={filters.sort}
            onChange={(e) => go({ sort: e.target.value as HireFilters["sort"] })}
          >
            <option value="newest">{t("Newest first", "جدیدترین")}</option>
            <option value="oldest">{t("Oldest first", "قدیمی‌ترین")}</option>
            <option value="role">{t("Role, A to Z", "عنوان شغل، الفبایی")}</option>
            <option value="closing">{t("Closing soonest", "زودتر تمام می‌شود")}</option>
          </select>
        </label>
      </div>
      <div className="mt-4 flex flex-wrap justify-between gap-3 text-sm">
        <label className="inline-flex cursor-pointer items-center gap-2 max-sm:min-h-11">
          <input
            type="checkbox"
            checked={filters.pending}
            onChange={(e) => go({ pending: e.target.checked })}
          />
          {t("Waiting for approval", "در انتظار تأیید")}
        </label>
        <p role="status" className="text-muted tabular-nums">
          {fa ? `${count(total)} پروژه` : `${count(total)} ${total === 1 ? "project" : "projects"}`}
        </p>
      </div>
      {!total && isFiltered(filters) ? (
        <p className="mt-5 text-sm">
          {t(
            "No projects match. Use fewer words, clear a filter or change the view.",
            "پروژه‌ای پیدا نشد. کلمه‌های کمتری بنویسید یا یک فیلتر را پاک کنید.",
          )}
        </p>
      ) : null}
    </section>
  );
}
