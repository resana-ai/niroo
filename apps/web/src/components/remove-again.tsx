"use client";

import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { RotateCcw } from "lucide-react";
import { useTranslations } from "next-intl";
import { useTransition } from "react";
import { removePublication } from "@/lib/actions/owner";

/** Retries taking a post down from the business's own channel after the channel refused it. */
export function RemoveAgain({ hireId, publicationId }: { hireId: string; publicationId: string }) {
  const t = useTranslations("hire.ownChannel");
  const toast = useToast();
  const [pending, start] = useTransition();

  function retry() {
    start(async () => {
      const result = await removePublication(publicationId, hireId);
      toast.show(result.ok ? t("retrying") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  return (
    <Button variant="outline" size="sm" loading={pending} onClick={retry}>
      <RotateCcw className="size-4" aria-hidden />
      {t("removeAgain")}
    </Button>
  );
}
