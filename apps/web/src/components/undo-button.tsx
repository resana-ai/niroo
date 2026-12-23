"use client";

import { useToast } from "@resana/ui/toast";
import { Undo2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useTransition } from "react";
import { undoActivity } from "@/lib/actions/owner";

export function UndoButton({ id }: { id: string }) {
  const t = useTranslations("activity");
  const toast = useToast();
  const [pending, start] = useTransition();
  return (
    <button
      type="button"
      disabled={pending}
      onClick={() =>
        start(async () => {
          const result = await undoActivity(id);
          toast.show(result.ok ? t("undone") : (result.problem.detail ?? t("undoFailed")), {
            tone: result.ok ? "success" : "danger",
          });
        })
      }
      className="inline-flex h-8 shrink-0 items-center gap-1 self-center rounded-full border border-line px-3 text-xs font-semibold hover:bg-fg/5"
    >
      <Undo2 className="size-3.5" aria-hidden />
      {t("undo")}
    </button>
  );
}
