"use client";

import { NirooMark } from "@resana/ui/product-icon";
import { SectionTitle } from "@resana/ui/section-title";
import { ChevronDown, Mic } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState } from "react";
import type { Transcript as Item } from "@/lib/api/types";
import { formatTime, type Locale } from "@/lib/format";

const PREVIEW = 6;

export function Transcript({ items }: { items: Item[] }) {
  const t = useTranslations("candidate.transcript");
  const locale = useLocale() as Locale;
  const [all, setAll] = useState(false);
  if (!items.length) return null;
  const shown = all ? items : items.slice(-PREVIEW);
  return (
    <section className="animate-rise">
      <div className="mb-3 flex items-end justify-between gap-3">
        <div>
          <SectionTitle className="text-lg font-bold">{t("title")}</SectionTitle>
          <p className="text-sm text-muted">{t("body", { count: items.length })}</p>
        </div>
        {items.length > PREVIEW ? (
          <button
            type="button"
            onClick={() => setAll(!all)}
            className="inline-flex items-center gap-1 text-sm font-semibold text-accent"
          >
            {all ? t("less") : t("all")}
            <ChevronDown className={`size-4 transition ${all ? "rotate-180" : ""}`} aria-hidden />
          </button>
        ) : null}
      </div>
      <ol className="flex flex-col gap-2.5 rounded-card border border-line bg-bg/60 p-4">
        {shown.map((item, index) => (
          <li
            key={`${item.at}-${index}`}
            className={`flex gap-2 ${item.direction === "in" ? "flex-row-reverse" : ""}`}
          >
            {item.direction === "out" ? (
              <span className="mt-1 shrink-0">
                <NirooMark size={22} />
              </span>
            ) : null}
            <div
              className={`max-w-[85%] rounded-xl px-3.5 py-2 text-sm leading-7 ${
                item.direction === "in"
                  ? "rounded-ee-md bg-sky/15"
                  : "rounded-es-md border border-line bg-surface"
              }`}
            >
              {item.from_voice ? (
                <Mic className="me-1 inline size-3.5 text-accent" aria-label={t("voice")} />
              ) : null}
              <span className="whitespace-pre-line">{item.text}</span>
              <time className="mt-0.5 block text-end text-[11px] text-muted" dateTime={item.at}>
                {formatTime(item.at, locale)}
              </time>
            </div>
          </li>
        ))}
      </ol>
    </section>
  );
}
