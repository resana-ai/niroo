"use client";

import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { Sparkles } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useTransition } from "react";
import { answerPool } from "@/lib/actions/candidate";
import { formatDate, type Locale } from "@/lib/format";

export function CandidatePool({
  token,
  business,
  until,
}: {
  token: string;
  business: string;
  until: string | null;
}) {
  const t = useTranslations("me.pool");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [pending, start] = useTransition();

  function answer(join: boolean) {
    start(async () => {
      const result = await answerPool(token, join);
      if (!result.ok) {
        toast.show(result.problem.detail ?? t("failed"), { tone: "danger" });
        return;
      }
      toast.show(join ? t("joined") : t("left"), { tone: "success" });
    });
  }

  return (
    <section
      aria-labelledby="pool-title"
      className="rounded-card border border-line bg-surface p-5 shadow-soft"
    >
      <h2 id="pool-title" className="flex items-center gap-2 font-bold">
        <Sparkles className="size-5 text-violet-700 dark:text-violet" aria-hidden />
        {until ? t("memberTitle") : t("offerTitle")}
      </h2>
      <p className="mt-1 text-sm leading-7 text-muted">
        {until
          ? t("memberBody", { business, date: formatDate(until, locale, true) })
          : t("offerBody", { business })}
      </p>
      <div className="mt-4 flex flex-wrap gap-2">
        {until ? (
          <Button variant="outline" size="sm" loading={pending} onClick={() => answer(false)}>
            {t("leave")}
          </Button>
        ) : (
          <Button variant="primary" size="sm" loading={pending} onClick={() => answer(true)}>
            {t("join")}
          </Button>
        )}
      </div>
    </section>
  );
}
