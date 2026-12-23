"use client";

import { useId, useState } from "react";
import { ArrowUpRight, Check, ChevronDown, ClipboardCopy, ListChecks } from "lucide-react";
import { Link } from "@/i18n/navigation";
import { prioritize, summary, type Label, type WorkItem } from "@/lib/work-plan";
import styles from "./work-plan.module.css";

interface Props {
  items: WorkItem[];
  heading: Label;
  context: Label;
  persian: boolean;
}

/** Local review marks never change the status of an application or a hiring project. */
export function WorkPlan({ items, heading, context, persian }: Props) {
  const section = useId();
  const [fa, setFa] = useState(persian);
  const [expanded, setExpanded] = useState(false);
  const [onlyUrgent, setOnlyUrgent] = useState(false);
  const [reviewed, setReviewed] = useState<string[]>([]);
  const [copied, setCopied] = useState("");
  const [manual, setManual] = useState(false);
  const locale = fa ? "fa" : "en";
  const label = (value: Label) => value[fa ? 1 : 0];
  const number = (n: number) => n.toLocaleString(locale);
  const outstanding = prioritize(items.filter((item) => !reviewed.includes(item.id)));
  const urgent = outstanding.filter((item) => item.urgent);
  const visible = onlyUrgent ? urgent : outstanding;
  const text = summary(visible, fa);
  const count = items.length - outstanding.length;
  if (!items.length) return null;

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(text);
      setManual(false);
    } catch {
      setManual(true);
    }
  }

  return (
    <section className={styles.plan} dir={fa ? "rtl" : "ltr"} lang={locale} data-work-plan="">
      <button
        type="button"
        className={styles.disclosure}
        aria-expanded={expanded}
        aria-controls={section}
        onClick={() => setExpanded(!expanded)}
      >
        <ListChecks aria-hidden />
        <strong>{label(heading)}</strong>
        <small aria-live="polite">
          {number(outstanding.length)} {fa ? "مانده" : "remaining"}
          {urgent.length ? " · " + number(urgent.length) + (fa ? " در اولویت" : " priority") : ""}
        </small>
        <ChevronDown aria-hidden />
      </button>
      <div id={section} hidden={!expanded}>
        <p>{label(context)}</p>
        <div className={styles.toolbar}>
          <button type="button" aria-pressed={!onlyUrgent} onClick={() => setOnlyUrgent(false)}>
            {fa ? "همه" : "All"} · {number(outstanding.length)}
          </button>
          <button type="button" aria-pressed={onlyUrgent} onClick={() => setOnlyUrgent(true)}>
            {fa ? "اولویت‌دار" : "Priority"} · {number(urgent.length)}
          </button>
          <button
            type="button"
            onClick={() => setFa(!fa)}
            lang={fa ? "en" : "fa"}
            aria-label={fa ? "English" : "فارسی"}
          >
            <span dir="ltr">{fa ? "EN" : "FA"}</span>
          </button>
          <button type="button" onClick={copy} disabled={!visible.length}>
            {copied && text === copied ? <Check aria-hidden /> : <ClipboardCopy aria-hidden />}
            {copied && text === copied
              ? fa
                ? "کپی شد"
                : "Copied"
              : fa
                ? "کپی تعدادها، بدون نام"
                : "Copy counts only"}
          </button>
        </div>
        {manual && text && (
          <textarea
            aria-label={fa ? "خلاصه برای کپی" : "Copy this summary"}
            value={text}
            readOnly
            onFocus={(e) => e.currentTarget.select()}
          />
        )}
        <div className={styles.rows}>
          {visible.map((item) => (
            <div className={styles.row} key={item.id}>
              <input
                type="checkbox"
                checked={false}
                aria-label={(fa ? "بررسی شد · " : "Mark reviewed · ") + item.title}
                onChange={() => setReviewed((old) => [...old, item.id])}
              />
              <Link href={item.href} prefetch={false}>
                <div>
                  <bdi>{item.title}</bdi>
                  <small>{label(item.detail)}</small>
                </div>
                <strong>{label(item.action)}</strong>
                <ArrowUpRight aria-hidden />
              </Link>
            </div>
          ))}
        </div>
        {!visible.length && (
          <p role="status">
            {onlyUrgent && outstanding.length
              ? fa
                ? "مورد اولویت‌داری باقی نمانده است."
                : "No priority items left."
              : fa
                ? "همه موارد این فهرست بررسی شدند."
                : "You’ve reviewed this list."}
          </p>
        )}
        <div className={styles.footer}>
          <small>
            {fa
              ? "این علامت فقط برای خودتان در همین صفحه است و چیزی را عوض نمی‌کند."
              : "Checks clear on reload and leave records unchanged."}
          </small>
          {count > 0 && (
            <button type="button" onClick={() => setReviewed([])}>
              {fa ? "بازگرداندن" : "Restore"} · {number(count)}
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
