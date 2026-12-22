"use client";

import { Search, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useState, useTransition } from "react";
import { usePathname, useRouter } from "@/i18n/navigation";

const GROUPS = [
  "all",
  "active",
  "screened",
  "shortlisted",
  "interview",
  "hired",
  "closed",
] as const;
const BANDS = ["strong", "possible", "weak"] as const;

export function CandidateFilters({
  group,
  band,
  q,
}: {
  group: string | null;
  band: string | null;
  q: string;
}) {
  const t = useTranslations("candidates");
  const bands = useTranslations("states.band");
  const router = useRouter();
  const pathname = usePathname();
  const [text, setText] = useState(q);
  const [pending, start] = useTransition();
  const [requested, setRequested] = useState(q);
  const [previous, setPrevious] = useState(q);
  const [composing, setComposing] = useState(false);
  if (previous !== q) {
    setPrevious(q);
    if (q !== requested) {
      setText(q);
      setRequested(q);
    }
  }

  function go(next: { group?: string | null; band?: string | null; q?: string | null }) {
    const merged = { group, band, q: text.trim() || null, ...next };
    setRequested(merged.q ?? "");
    const query = new URLSearchParams(
      Object.entries(merged).filter((entry): entry is [string, string] => Boolean(entry[1])),
    );
    start(() =>
      router.replace(query.size ? `${pathname}?${query.toString()}` : pathname, { scroll: false }),
    );
  }

  useEffect(() => {
    if (composing || text.trim() === requested) return;
    const timer = window.setTimeout(() => go({}), 350);
    return () => window.clearTimeout(timer);
  });

  return (
    <div
      className={`flex min-w-0 flex-col gap-3 transition-opacity ${pending ? "opacity-70" : ""}`}
    >
      <div className="relative w-full lg:w-80">
        <Search
          className="pointer-events-none absolute start-3 top-1/2 size-4 -translate-y-1/2 text-muted"
          aria-hidden
        />
        <label htmlFor="candidate-search" className="sr-only">
          {t("search")}
        </label>
        <input
          id="candidate-search"
          type="search"
          value={text}
          maxLength={80}
          onCompositionStart={() => setComposing(true)}
          onCompositionEnd={() => setComposing(false)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.nativeEvent.isComposing) go({});
          }}
          onChange={(event) => setText(event.target.value)}
          placeholder={t("searchPlaceholder")}
          className="h-11 w-full [&::-webkit-search-cancel-button]:hidden rounded-control border border-line bg-surface ps-9 pe-11 text-[15px]"
        />
        {text ? (
          <button
            type="button"
            onClick={() => {
              setText("");
              go({ q: null });
            }}
            aria-label={t("clearSearch")}
            className="absolute end-0 top-1/2 grid size-11 -translate-y-1/2 place-items-center rounded-full text-muted hover:bg-fg/5"
          >
            <X className="size-4" aria-hidden />
          </button>
        ) : null}
      </div>
      <div
        className="flex flex-wrap gap-1.5 [&>button]:min-h-11 max-sm:[&>button]:min-w-11 sm:[&>button]:min-h-10"
        role="group"
        aria-label={t("statusFilter")}
      >
        {GROUPS.map((key) => {
          const selected = (group ?? "all") === key;
          return (
            <button
              key={key}
              type="button"
              aria-pressed={selected}
              onClick={() => go({ group: key === "all" ? null : key })}
              className={`whitespace-nowrap rounded-full border px-3 py-1 text-sm font-medium transition ${
                selected
                  ? "border-transparent bg-fg text-bg"
                  : "border-line text-muted hover:text-fg"
              }`}
            >
              {t(`groups.${key}`)}
            </button>
          );
        })}
        <span className="mx-1 w-px shrink-0 bg-line" aria-hidden />
        {BANDS.map((key) => {
          const selected = band === key;
          return (
            <button
              key={key}
              type="button"
              aria-pressed={selected}
              onClick={() => go({ band: selected ? null : key })}
              className={`whitespace-nowrap rounded-full border px-3 py-1 text-sm font-medium transition ${
                selected
                  ? "border-violet bg-violet/12 text-violet-700 dark:text-violet"
                  : "border-line text-muted hover:text-fg"
              }`}
            >
              {bands(key)}
            </button>
          );
        })}
      </div>
    </div>
  );
}
