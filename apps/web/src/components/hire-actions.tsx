"use client";

import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { useToast } from "@resana/ui/toast";
import { Ban, Check, Copy, Pause, Play, Square } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { hireAction } from "@/lib/actions/owner";

type Verb = "pause" | "resume" | "stop-collecting" | "cancel" | "duplicate";
const CLOSED = new Set(["completed", "cancelled"]);
const DRAFT = new Set(["intake", "salary", "ad_draft", "awaiting_publish_approval"]);

export function HireActions({
  hireId,
  state,
  collecting,
}: {
  hireId: string;
  state: string;
  collecting: boolean;
}) {
  const t = useTranslations("hire.actions");
  const toast = useToast();
  const [confirm, setConfirm] = useState<"stop-collecting" | "cancel" | null>(null);
  const [pending, start] = useTransition();

  function run(verb: Verb) {
    start(async () => {
      const result = await hireAction(hireId, verb);
      setConfirm(null);
      toast.show(result.ok ? t(`done.${verb}`) : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  if (CLOSED.has(state)) {
    return (
      <Button variant="outline" loading={pending} onClick={() => run("duplicate")}>
        <Copy className="size-4" aria-hidden />
        {t("duplicate")}
      </Button>
    );
  }
  return (
    <div className="flex flex-wrap gap-2">
      {state === "paused" ? (
        <Button variant="solid" loading={pending} onClick={() => run("resume")}>
          <Play className="size-4" aria-hidden />
          {t("resume")}
        </Button>
      ) : DRAFT.has(state) ? null : (
        <Button variant="outline" loading={pending} onClick={() => run("pause")}>
          <Pause className="size-4" aria-hidden />
          {t("pause")}
        </Button>
      )}
      {collecting && !DRAFT.has(state) && state !== "paused" ? (
        <Button variant="ghost" disabled={pending} onClick={() => setConfirm("stop-collecting")}>
          <Square className="size-4" aria-hidden />
          {t("stop-collecting")}
        </Button>
      ) : null}
      <Button
        variant="ghost"
        disabled={pending}
        onClick={() => setConfirm("cancel")}
        className="text-red-copper-700 dark:text-red-copper"
      >
        <Ban className="size-4" aria-hidden />
        {t("cancel")}
      </Button>
      <Dialog
        open={confirm !== null}
        onClose={() => setConfirm(null)}
        title={confirm ? t(`confirm.${confirm}.title`) : ""}
      >
        {confirm ? (
          <div className="flex flex-col gap-5">
            <p className="leading-8 text-muted">{t(`confirm.${confirm}.body`)}</p>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setConfirm(null)}>
                <Check aria-hidden />
                {t("keep")}
              </Button>
              <Button
                variant={confirm === "cancel" ? "danger" : "solid"}
                loading={pending}
                onClick={() => run(confirm)}
              >
                {t(`confirm.${confirm}.action`)}
              </Button>
            </div>
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}
