"use client";

import { useState } from "react";
import { ArrowUpRight, Sparkles } from "lucide-react";
import { launchUrl, reviewLinks } from "@/lib/copilot-launcher";
import { ProjectSelect } from "./project-select";
import styles from "./copilot-launcher.module.css";

export function CopilotLauncher({
  base,
  org,
  items,
  persian = false,
  dashboard = false,
}: {
  base?: string | undefined;
  org?: string | null | undefined;
  items: { value: string; label: string }[];
  persian?: boolean;
  dashboard?: boolean;
}) {
  const [selected, setSelected] = useState("");
  const [fa, setFa] = useState(persian);
  const [workflow, setWorkflow] = useState("");
  const [days, setDays] = useState("30");
  const item = items.find((row) => row.value === selected) ?? items[0];
  const lang = fa ? "fa" : "en";
  const contextual = item && launchUrl(base, org, item.value, lang);
  const reviews = dashboard ? reviewLinks(base, org, lang, days) : [];
  const contextTitle = ["Review a hiring project", "بررسی پروژهٔ استخدام"][fa ? 1 : 0];
  const contextNote = [
    "Check which channels convert visits to interviews and where hiring slows down.",
    "مسیر بازدید تا مصاحبه را به تفکیک کانال و زمان رسیدن به استخدام بررسی کنید.",
  ][fa ? 1 : 0];
  const field = fa ? "پروژه" : "Project";
  const contextMode = !!contextual && (!dashboard || workflow === "context");
  const current = contextMode
    ? undefined
    : (reviews.find((row) => row.playbook === workflow) ?? reviews[0]);
  const href = current?.href ?? contextual;
  if (!href) return null;

  const title = dashboard ? (fa ? "دستیار استخدام" : "Hire Copilot") : contextTitle;

  return (
    <section
      data-copilot-launcher=""
      className={styles.launch}
      lang={lang}
      dir={fa ? "rtl" : "ltr"}
      aria-label={title}
    >
      <div className={styles.copy}>
        <h2>
          <Sparkles aria-hidden />
          {title}
        </h2>
        {dashboard && (
          <div
            className={styles.actions}
            role="group"
            aria-label={fa ? "انتخاب بررسی" : "Choose a review"}
          >
            {reviews.map((row) => (
              <button
                key={row.playbook}
                type="button"
                aria-pressed={row === current}
                onClick={() => setWorkflow(row.playbook)}
              >
                {row.label}
              </button>
            ))}
            {contextual && (
              <button
                type="button"
                aria-pressed={contextMode}
                onClick={() => setWorkflow("context")}
              >
                {contextTitle}
              </button>
            )}
          </div>
        )}
        <p>{current?.detail ?? contextNote}</p>
      </div>
      <div className={styles.controls}>
        {contextMode && item ? (
          <ProjectSelect
            label={field}
            items={items}
            value={item.value}
            choose={setSelected}
            fa={fa}
          />
        ) : current?.playbook !== "market_comparison" ? (
          <label>
            {fa ? "بازه‌ی زمانی" : "Period"}
            <select value={days} onChange={(e) => setDays(e.target.value)}>
              {[7, 30, 90].map((n) => (
                <option key={n} value={n}>
                  {fa ? n.toLocaleString("fa") + " روز گذشته" : "Last " + n + " days"}
                </option>
              ))}
            </select>
          </label>
        ) : null}
        <a href={href} rel="noopener noreferrer" target="_blank" referrerPolicy="no-referrer">
          {fa ? "دیدن در دستیار" : "Preview in Copilot"} <ArrowUpRight aria-hidden />
        </a>
      </div>
      <footer>
        <span>
          {fa
            ? "تا خودتان در دستیار شروع نکنید، کاری انجام نمی‌شود."
            : "You decide when to run this in Copilot."}
        </span>

        <button
          type="button"
          onClick={() => setFa(!fa)}
          lang={fa ? "en" : "fa"}
          aria-label={fa ? "English" : "فارسی"}
        >
          <span dir="ltr">{fa ? "EN" : "FA"}</span>
        </button>
      </footer>
    </section>
  );
}
