"use client";

import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { Check, Sparkles, Wand2 } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { CopyButton } from "@/components/copy-button";
import { useReadOnly } from "@/components/read-only";
import { decideApproval, regenerateAd } from "@/lib/actions/owner";
import { formatNumber, type Locale } from "@/lib/format";

const LIMITS: Record<string, number> = { resana: 3000, channel: 700, divar: 1000, boards: 3000 };
const ORDER = ["resana", "channel", "divar", "boards"];
const QUICK = ["shorter", "formal", "friendly", "salary"] as const;

export function AdEditor({
  hireId,
  variants,
  status,
  version,
  pendingAction,
}: {
  hireId: string;
  variants: Record<string, { title: string; body: string }>;
  status: string;
  version: number;
  pendingAction: string | null;
}) {
  const t = useTranslations("ad");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const keys = ORDER.filter((key) => variants[key]);
  const [active, setActive] = useState(keys[0] ?? "resana");
  const [instruction, setInstruction] = useState("");
  const [pending, start] = useTransition();
  const readOnly = useReadOnly();
  const variant = variants[active];

  function rewrite(text: string, custom = false) {
    if (pending || !text.trim()) return;
    start(async () => {
      const result = await regenerateAd(hireId, text);
      if (result.ok) {
        if (custom) setInstruction((current) => (current === text ? "" : current));
        toast.show(t("rewritten", { version: result.data.version }), { tone: "success" });
      } else {
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
      }
    });
  }

  function approve() {
    if (!pendingAction) return;
    start(async () => {
      const result = await decideApproval(pendingAction, "approve");
      toast.show(result.ok ? t("approved") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  return (
    <section className="overflow-hidden rounded-card border border-line bg-surface shadow-soft">
      <div className="flex flex-wrap items-center gap-2 border-b border-line px-5 py-4">
        <span className="text-lg font-bold">{t("title")}</span>
        <Badge tone={status === "approved" ? "success" : "copper"}>
          v{version} · {t.has(`status.${status}`) ? t(`status.${status}`) : status}
        </Badge>
        {pendingAction && !readOnly ? (
          <Button
            variant="primary"
            size="sm"
            className="ms-auto"
            loading={pending}
            onClick={approve}
          >
            <Check className="size-4" aria-hidden />
            {t("approve")}
          </Button>
        ) : null}
      </div>
      <div role="tablist" aria-label={t("channels")} className="flex flex-wrap gap-1 px-4 pt-3">
        {keys.map((key) => (
          <button
            key={key}
            role="tab"
            type="button"
            aria-selected={key === active}
            onClick={() => setActive(key)}
            className={`whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-semibold transition max-sm:min-h-11 ${
              key === active ? "bg-fg text-bg" : "text-muted hover:bg-fg/5"
            }`}
          >
            {t(`variants.${key}`)}
          </button>
        ))}
      </div>
      {variant ? (
        <div role="tabpanel" className="flex flex-col gap-3 p-5">
          <div className="flex items-start justify-between gap-3">
            <h2 className="min-w-0 text-lg font-bold [overflow-wrap:anywhere]">{variant.title}</h2>
            <CopyButton value={`${variant.title}\n\n${variant.body}`} />
          </div>
          <p className="whitespace-pre-line rounded-control bg-bg p-4 leading-8 [overflow-wrap:anywhere]">
            {variant.body}
          </p>
          <p className="text-end text-xs text-muted tabular-nums">
            {t("chars", {
              count: formatNumber(variant.body.length, locale),
              limit: formatNumber(LIMITS[active] ?? 3000, locale),
            })}
          </p>
        </div>
      ) : null}
      {readOnly ? null : (
        <form
          className="flex flex-col gap-3 border-t border-line bg-raised p-5"
          onSubmit={(event) => {
            event.preventDefault();
            rewrite(instruction, true);
          }}
        >
          <label htmlFor="ad-instruction" className="flex items-center gap-2 text-sm font-bold">
            <Wand2 className="size-4 text-violet-700 dark:text-violet" aria-hidden />
            {t("rewriteTitle")}
          </label>
          <div className="flex flex-wrap gap-2">
            {QUICK.map((key) => (
              <button
                key={key}
                type="button"
                disabled={pending}
                onClick={() => rewrite(t(`quick.${key}`))}
                className="rounded-full border border-line bg-surface px-3 py-1 text-sm hover:border-violet max-sm:min-h-11"
              >
                {t(`quick.${key}`)}
              </button>
            ))}
          </div>
          <div className="flex gap-2">
            <input
              id="ad-instruction"
              value={instruction}
              onChange={(event) => setInstruction(event.target.value)}
              placeholder={t("rewritePlaceholder")}
              className="h-11 min-w-0 flex-1 rounded-control border border-line bg-surface px-3"
            />
            <Button type="submit" variant="solid" loading={pending} disabled={!instruction.trim()}>
              <Sparkles className="size-4" aria-hidden />
              {t("rewrite")}
            </Button>
          </div>
          <p className="text-xs leading-6 text-muted">{t("rewriteHint")}</p>
        </form>
      )}
    </section>
  );
}
