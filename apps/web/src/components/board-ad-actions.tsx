"use client";

import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { useToast } from "@resana/ui/toast";
import { Check, ScanSearch, Square } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { removePublication, readBoardApplicants } from "@/lib/actions/owner";

/** "Read applicants now" and "Close ad" for a board ad the paired browser runs. */
export function BoardAdActions({
  hireId,
  publicationId,
  canRead,
}: {
  hireId: string;
  publicationId: string;
  canRead: boolean;
}) {
  const t = useTranslations("hire.boards");
  const toast = useToast();
  const [confirm, setConfirm] = useState(false);
  const [pending, start] = useTransition();

  function read() {
    start(async () => {
      const result = await readBoardApplicants(publicationId, hireId);
      toast.show(result.ok ? t("syncQueued") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  function close() {
    start(async () => {
      const result = await removePublication(publicationId, hireId);
      setConfirm(false);
      toast.show(result.ok ? t("closing") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  return (
    <div className="flex flex-wrap items-center gap-2">
      {canRead ? (
        <Button variant="outline" size="sm" loading={pending} onClick={read}>
          <ScanSearch className="size-4" aria-hidden />
          {t("syncNow")}
        </Button>
      ) : null}
      <Button variant="ghost" size="sm" disabled={pending} onClick={() => setConfirm(true)}>
        <Square className="size-4" aria-hidden />
        {t("close")}
      </Button>
      <Dialog open={confirm} onClose={() => setConfirm(false)} title={t("confirmTitle")}>
        <div className="flex flex-col gap-5">
          <p className="leading-8 text-muted">{t("confirmBody")}</p>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setConfirm(false)}>
              <Check aria-hidden />
              {t("keep")}
            </Button>
            <Button variant="danger" loading={pending} onClick={close}>
              {t("close")}
            </Button>
          </div>
        </div>
      </Dialog>
    </div>
  );
}
