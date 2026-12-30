"use client";

import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { Brain, Trash2 } from "lucide-react";
import { useLocale, useNow, useTranslations } from "next-intl";
import { useTransition } from "react";
import { Panel } from "@/components/settings/panel";
import { forgetMemory } from "@/lib/actions/settings";
import { relativeTime, type Locale } from "@/lib/format";

interface Item {
  id: string;
  key: string;
  value: string;
  updated_at?: string | null;
}

export function MemoryList({ items }: { items: Item[] }) {
  const t = useTranslations("settings.memory");
  const locale = useLocale() as Locale;
  const now = useNow({ updateInterval: 30_000 });
  const toast = useToast();
  const [pending, run] = useTransition();

  function forget(id: string) {
    run(async () => {
      const result = await forgetMemory(id);
      toast.show(result.ok ? t("forgotten") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  return (
    <Panel title={t("title")} description={t("description")}>
      {items.length ? (
        <ul className="flex flex-col divide-y divide-line">
          {items.map((item) => (
            <li key={item.id} className="flex items-start gap-3 py-3">
              <Brain
                className="mt-1 size-4 shrink-0 text-violet-700 dark:text-violet"
                aria-hidden
              />
              <div className="min-w-0 flex-1">
                <p className="text-sm text-muted">
                  {t.has(`keys.${item.key}`) ? t(`keys.${item.key}`) : item.key}
                </p>
                <p className="font-medium leading-7">{item.value}</p>
                {item.updated_at ? (
                  <p className="text-xs text-muted">
                    {relativeTime(item.updated_at, locale, now.getTime())}
                  </p>
                ) : null}
              </div>
              <Button
                variant="ghost"
                size="icon"
                aria-label={t("forget")}
                disabled={pending}
                onClick={() => forget(item.id)}
              >
                <Trash2 className="size-4" aria-hidden />
              </Button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-muted">{t("empty")}</p>
      )}
    </Panel>
  );
}
