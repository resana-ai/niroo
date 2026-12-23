"use client";

import { Avatar } from "@resana/ui/avatar";
import { Button } from "@resana/ui/button";
import { SectionTitle } from "@resana/ui/section-title";
import { Segmented } from "@resana/ui/segmented";
import { useToast } from "@resana/ui/toast";
import { CircleAlert, CircleCheck, RefreshCw } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { Band } from "@/components/badges";
import { InterviewPlanner } from "@/components/interview-planner";
import { RejectionPanel } from "@/components/rejection-panel";
import { Link } from "@/i18n/navigation";
import { chooseShortlist, refreshShortlist } from "@/lib/actions/owner";
import type { Shortlist } from "@/lib/api/types";
import { formatNumber, type Locale } from "@/lib/format";
import { Editable, useReadOnly } from "@/components/read-only";

type Choice = "interview" | "later" | "no";

export function ShortlistBoard({
  hireId,
  shortlist,
  rejections,
  generated,
  closed = false,
}: {
  hireId: string;
  closed?: boolean;
  shortlist: Shortlist;
  rejections: { candidate_id: string; display_name: string; status: string; message: string }[];
  generated: string | null;
}) {
  const t = useTranslations("shortlist");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [choices, setChoices] = useState<Record<string, Choice | null>>(() =>
    Object.fromEntries(
      shortlist.items.map((item) => [item.shortlist_item_id, item.owner_choice ?? null]),
    ),
  );
  const [pending, start] = useTransition();
  const [refreshing, startRefresh] = useTransition();
  const readOnly = useReadOnly() || closed;

  function choose(itemId: string, choice: Choice) {
    const previous = choices[itemId] ?? null;
    setChoices((current) => ({ ...current, [itemId]: choice }));
    start(async () => {
      const result = await chooseShortlist(itemId, choice, hireId);
      if (!result.ok) {
        setChoices((current) => ({ ...current, [itemId]: previous }));
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
      }
    });
  }

  function refresh() {
    startRefresh(async () => {
      const result = await refreshShortlist(hireId);
      toast.show(result.ok ? t("refreshed") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  const invited = shortlist.items.filter((item) => choices[item.shortlist_item_id] === "interview");

  return (
    <div className="grid gap-8 lg:grid-cols-[1.6fr_1fr]">
      <div className="flex flex-col gap-4">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <SectionTitle className="text-lg font-bold">
              {t("title", {
                count: formatNumber(shortlist.items.length, locale),
                total: formatNumber(shortlist.screened_count, locale),
              })}
            </SectionTitle>
            {generated ? (
              <p className="text-sm text-muted">{t("generated", { when: generated })}</p>
            ) : null}
          </div>
          {readOnly ? null : (
            <Button variant="ghost" size="sm" loading={refreshing} onClick={refresh}>
              <RefreshCw className="size-4" aria-hidden />
              {t("refresh")}
            </Button>
          )}
        </div>
        <ol className="flex flex-col gap-3">
          {shortlist.items.map((item, index) => {
            const choice = choices[item.shortlist_item_id] ?? null;
            return (
              <li
                key={item.shortlist_item_id}
                className={`rounded-card border bg-surface p-5 shadow-soft transition ${
                  choice === "interview"
                    ? "border-transparent ring-flow"
                    : choice === "no"
                      ? "border-line opacity-70"
                      : "border-line"
                }`}
                style={{ animation: `rise 360ms var(--ease-flow) ${index * 60}ms both` }}
              >
                <div className="flex items-start gap-3">
                  <span className="grid size-8 shrink-0 place-items-center rounded-full bg-flow text-sm font-bold text-white">
                    {formatNumber(item.rank, locale)}
                  </span>
                  <Avatar name={item.display_name} size={44} />
                  <div className="min-w-0 flex-1">
                    <p className="flex flex-wrap items-center gap-2">
                      <Link
                        href={`/candidates/${item.candidate_id}`}
                        className="text-lg font-bold hover:underline"
                      >
                        {item.display_name}
                      </Link>
                      <Band band={item.band} />
                    </p>
                    <ul className="mt-3 flex flex-col gap-1.5 text-sm leading-7">
                      {item.reasons.map((reason) => (
                        <li key={reason.text} className="flex gap-2">
                          <CircleCheck
                            className="mt-1.5 size-4 shrink-0 text-success-700 dark:text-success"
                            aria-hidden
                          />
                          {reason.text}
                        </li>
                      ))}
                      {item.concerns.map((concern) => (
                        <li key={concern} className="flex gap-2 text-muted">
                          <CircleAlert
                            className="mt-1.5 size-4 shrink-0 text-copper-700 dark:text-copper"
                            aria-hidden
                          />
                          {concern}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
                <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
                  <Segmented<Choice>
                    label={t("choiceLabel", { name: item.display_name })}
                    value={choice}
                    disabled={pending || readOnly}
                    onChange={(value) => choose(item.shortlist_item_id, value)}
                    options={[
                      { value: "interview", label: t("choices.interview"), tone: "sky" },
                      { value: "later", label: t("choices.later"), tone: "copper" },
                      { value: "no", label: t("choices.no"), tone: "danger" },
                    ]}
                  />
                  <Link
                    href={`/candidates/${item.candidate_id}`}
                    className="text-sm font-semibold text-accent hover:underline"
                  >
                    {t("profile")}
                  </Link>
                </div>
              </li>
            );
          })}
        </ol>
        {shortlist.rest_summary ? (
          <p className="rounded-card bg-fg/4 p-4 text-sm leading-7 text-muted">
            {shortlist.rest_summary}
          </p>
        ) : null}
      </div>
      <aside className="flex flex-col gap-6">
        {closed ? null : (
          <Editable>
            <InterviewPlanner
              hireId={hireId}
              invited={invited.map((item) => ({ id: item.candidate_id, name: item.display_name }))}
            />
          </Editable>
        )}
        <Editable>
          <RejectionPanel hireId={hireId} items={rejections} />
        </Editable>
      </aside>
    </div>
  );
}

export function BuildShortlist({ hireId, count }: { hireId: string; count: number }) {
  const t = useTranslations("shortlist");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [pending, start] = useTransition();
  return (
    <Button
      variant="primary"
      loading={pending}
      onClick={() =>
        start(async () => {
          const result = await refreshShortlist(hireId);
          if (!result.ok)
            toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
              tone: "danger",
            });
        })
      }
    >
      <RefreshCw className="size-4" aria-hidden />
      {t("buildNow", { count: formatNumber(count, locale) })}
    </Button>
  );
}
