"use client";

import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { NirooMark } from "@resana/ui/product-icon";
import { ArrowLeft, Check, CircleAlert, SendHorizontal, Sparkles } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useEffect, useRef, useState, useTransition } from "react";
import { Link, useRouter } from "@/i18n/navigation";
import { answerIntake, decideApproval, startHire } from "@/lib/actions/owner";
import type { IntakeOut } from "@/lib/api/types";
import { formatRange, type Locale } from "@/lib/format";

interface Bubble {
  from: "owner" | "niroo";
  text: string;
  tone?: "warning";
}

const EXAMPLES = ["barista", "cashier", "courier"] as const;

function bubblesOf(state: IntakeOut | null): Bubble[] {
  return (state?.transcript ?? []).map((line) => ({
    from: line.author,
    text: line.text,
    ...(line.tone === "warning" ? { tone: "warning" as const } : {}),
  }));
}

export function IntakeChat({ hireId, initial }: { hireId?: string; initial?: IntakeOut | null }) {
  const t = useTranslations("intake");
  const locale = useLocale() as Locale;
  const [hire, setHire] = useState<string | undefined>(hireId);
  const [state, setState] = useState<IntakeOut | null>(initial ?? null);
  const [sending, setSending] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [problem, setProblem] = useState<{ code?: string; text: string } | null>(null);
  const [published, setPublished] = useState(false);
  const [pending, start] = useTransition();
  const end = useRef<HTMLDivElement>(null);
  const router = useRouter();
  const bubbles = [
    ...bubblesOf(state),
    ...(sending ? [{ from: "owner" as const, text: sending }] : []),
  ];

  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [bubbles.length, state?.pending_action_id]);

  function send(message: string) {
    const value = message.trim();
    if (!value || pending) return;
    setText("");
    setProblem(null);
    setSending(value);
    start(async () => {
      const result = hire ? await answerIntake(hire, value) : await startHire(value);
      setSending(null);
      if (result.ok) {
        setState(result.data);
        setHire(result.data.hire_id);
        if (!hire) router.replace(`/hires/${result.data.hire_id}`, { scroll: false });
      } else {
        setText(value);
        setProblem({
          code: result.problem.code,
          text: result.problem.detail ?? result.problem.title ?? t("failed"),
        });
      }
    });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    send(text);
  }

  function publish() {
    const action = state?.pending_action_id;
    if (!action) return;
    start(async () => {
      const result = await decideApproval(action, "approve");
      if (result.ok) setPublished(true);
      else
        setProblem({
          code: result.problem.code,
          text: result.problem.detail ?? result.problem.title ?? t("failed"),
        });
    });
  }

  const suggestion = state?.salary_suggestion;
  const understood = Object.entries(state?.understood ?? {}).filter(
    ([, value]) => value !== null && value !== "" && value !== false,
  );

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_18rem]">
      <section className="flex min-h-[28rem] flex-col overflow-hidden rounded-card border border-line bg-surface shadow-soft">
        <div className="flex flex-1 flex-col gap-3 overflow-y-auto p-4 sm:p-6" aria-live="polite">
          {bubbles.length === 0 ? (
            <div className="m-auto flex max-w-md flex-col items-center gap-4 py-8 text-center">
              <NirooMark size={52} />
              <p className="text-lg font-bold">{t("prompt")}</p>
              <p className="text-sm text-muted">{t("promptHint")}</p>
              <div className="flex flex-wrap justify-center gap-2">
                {EXAMPLES.map((key) => (
                  <button
                    key={key}
                    type="button"
                    onClick={() => send(t(`examples.${key}`))}
                    className="rounded-full border border-line px-3.5 py-1.5 text-sm transition hover:border-violet hover:bg-violet/8"
                  >
                    {t(`examples.${key}`)}
                  </button>
                ))}
              </div>
            </div>
          ) : null}
          {bubbles.map((bubble, index) => (
            <div
              key={`${index}-${bubble.text.slice(0, 12)}`}
              className={`flex animate-pop gap-2.5 ${bubble.from === "owner" ? "flex-row-reverse" : ""}`}
            >
              {bubble.from === "niroo" ? (
                <span className="mt-1 shrink-0">
                  <NirooMark size={26} />
                </span>
              ) : null}
              <p
                data-from={bubble.from}
                className={`max-w-[85%] whitespace-pre-line rounded-xl px-4 py-2.5 leading-8 ${
                  bubble.from === "owner"
                    ? "rounded-ee-md bg-ink-950 text-white dark:bg-sky/20 dark:text-fg"
                    : bubble.tone === "warning"
                      ? "rounded-es-md border border-copper/50 bg-copper/10"
                      : "rounded-es-md bg-fg/5"
                }`}
              >
                {bubble.tone === "warning" ? (
                  <CircleAlert className="me-1.5 inline size-4 text-copper-700" aria-hidden />
                ) : null}
                {bubble.text}
              </p>
            </div>
          ))}
          {pending ? (
            <div className="flex items-center gap-2.5">
              <NirooMark size={26} />
              <span className="flex gap-1 rounded-xl bg-fg/5 px-4 py-3">
                {[0, 1, 2].map((dot) => (
                  <span
                    key={dot}
                    className="size-2 animate-bounce rounded-full bg-muted"
                    style={{ animationDelay: `${dot * 120}ms` }}
                  />
                ))}
              </span>
            </div>
          ) : null}
          {state?.pending_action_id ? (
            <div className="mt-2 animate-pop rounded-card p-5 ring-flow">
              <p className="flex items-center gap-2 font-bold">
                <Sparkles className="size-5 text-violet-700 dark:text-violet" aria-hidden />
                {t("readyTitle")}
              </p>
              {state.summary?.length ? (
                <dl className="mt-3 grid gap-x-4 gap-y-1.5 text-sm sm:grid-cols-[auto_1fr]">
                  {(state.summary ?? []).map((row) => (
                    <div key={row.label} className="contents">
                      <dt className="text-muted">{row.label}</dt>
                      <dd className="font-medium">{row.value}</dd>
                    </div>
                  ))}
                </dl>
              ) : null}
              {published ? (
                <p className="mt-4 flex items-center gap-2 font-semibold text-success-700 dark:text-success">
                  <Check className="size-5" aria-hidden />
                  {t("published")}
                </p>
              ) : (
                <div className="mt-4 flex flex-wrap gap-2">
                  <Button variant="primary" loading={pending} onClick={publish}>
                    {t("publish")}
                  </Button>
                  <Link
                    href={`/hires/${state.hire_id}/ad`}
                    className="inline-flex h-11 items-center gap-2 rounded-control border border-line px-4 font-semibold hover:bg-fg/5"
                  >
                    {t("reviewAd")}
                    <ArrowLeft className="size-4 ltr:rotate-180" aria-hidden />
                  </Link>
                </div>
              )}
            </div>
          ) : null}
          <div ref={end} />
        </div>
        {problem ? (
          <div
            role="alert"
            className="mx-4 mb-2 rounded-control bg-red-copper/10 px-3 py-2 text-sm text-red-copper-700 dark:text-red-copper sm:mx-6"
          >
            {problem.text}
            {problem.code === "NIROO_PROJECT_CREDIT_REQUIRED" ? (
              <Link href="/settings/billing" className="ms-2 font-bold underline">
                {t("buyCredit")}
              </Link>
            ) : null}
          </div>
        ) : null}
        {state?.next_question?.id === "salary" && suggestion?.sufficient ? (
          <div className="flex flex-wrap gap-2 px-4 sm:px-6">
            <button
              type="button"
              onClick={() => send(t("acceptSuggestion"))}
              className="rounded-full bg-violet/12 px-3.5 py-1.5 text-sm font-semibold text-violet-700 dark:text-violet"
            >
              {t("useRange", { range: formatRange(suggestion.min, suggestion.max, locale) })}
            </button>
          </div>
        ) : null}
        {!state?.pending_action_id ? (
          <form onSubmit={submit} className="flex items-end gap-2 border-t border-line p-3 sm:p-4">
            <label className="sr-only" htmlFor="intake-text">
              {t("inputLabel")}
            </label>
            <textarea
              id="intake-text"
              rows={1}
              value={text}
              onChange={(event) => setText(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  send(text);
                }
              }}
              placeholder={bubbles.length ? t("answerPlaceholder") : t("placeholder")}
              className="max-h-40 min-h-12 flex-1 resize-none rounded-control border border-line bg-bg px-4 py-3 leading-7 focus-visible:border-accent"
            />
            <Button
              type="submit"
              variant="primary"
              size="icon"
              className="size-12"
              disabled={!text.trim()}
              loading={pending}
              aria-label={t("send")}
            >
              <SendHorizontal className="size-5 rtl:-scale-x-100" aria-hidden />
            </Button>
          </form>
        ) : null}
      </section>
      <aside className="flex flex-col gap-3">
        <div className="rounded-card border border-line bg-surface p-4">
          <p className="mb-3 text-sm font-bold">{t("understood")}</p>
          {understood.length ? (
            <ul className="flex flex-wrap gap-2">
              {understood.map(([key, value]) => (
                <li key={key}>
                  <Badge tone="sky">
                    {t.has(`fields.${key}`) ? t(`fields.${key}`) : key}
                    {value === true ? "" : `: ${String(value)}`}
                  </Badge>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-muted">{t("nothingYet")}</p>
          )}
          {state ? (
            <p className="mt-4 text-xs text-muted">
              {t("questionsLeft", { count: state.questions_left })}
            </p>
          ) : null}
        </div>
        <div className="rounded-card border border-line bg-surface p-4 text-sm leading-7 text-muted">
          <p className="mb-1 font-bold text-fg">{t("fairTitle")}</p>
          {t("fairBody")}
        </div>
      </aside>
    </div>
  );
}
