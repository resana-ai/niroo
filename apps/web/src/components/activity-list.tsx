import { Bot, Settings2, User } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import type { ActivityItem } from "@/lib/api/types";
import { relativeTime, type Locale } from "@/lib/format";
import { UndoButton } from "./undo-button";
import { Editable } from "@/components/read-only";

export function ActivityList({ items }: { items: ActivityItem[] }) {
  const t = useTranslations("activity");
  const locale = useLocale() as Locale;
  return (
    <ol className="relative flex flex-col gap-1">
      {items.map((item) => {
        const Icon = item.actor === "agent" ? Bot : item.actor === "system" ? Settings2 : User;
        return (
          <li key={item.id} className="flex gap-3 rounded-control px-2 py-2.5 hover:bg-fg/3">
            <span
              className={`mt-0.5 grid size-8 shrink-0 place-items-center rounded-full ${
                item.actor === "agent"
                  ? "bg-violet/15 text-violet-700 dark:text-violet"
                  : "bg-fg/6 text-muted"
              }`}
            >
              <Icon className="size-4" aria-hidden />
            </span>
            <div className="min-w-0 flex-1">
              <p className="text-pretty leading-7">{item.summary}</p>
              <p className="text-xs text-muted">
                {t(`actors.${item.actor}`, { name: item.actor_name ?? "" })} ·{" "}
                {relativeTime(item.at, locale)}
              </p>
            </div>
            <Editable>{item.undoable ? <UndoButton id={item.id} /> : null}</Editable>
          </li>
        );
      })}
    </ol>
  );
}
