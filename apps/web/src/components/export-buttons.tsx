"use client";

import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { FileText, Users } from "lucide-react";
import { useTranslations } from "next-intl";
import { useTransition } from "react";
import { requestExport } from "@/lib/actions/owner";

export function ExportButtons({ hireId }: { hireId: string }) {
  const t = useTranslations("hire");
  const toast = useToast();
  const [pending, start] = useTransition();
  function run(kind: "candidates_csv" | "project_pdf") {
    start(async () => {
      const result = await requestExport(kind, hireId);
      if (result.ok && result.data.url) window.location.assign(result.data.url);
      else
        toast.show(result.ok ? t("exportPending") : (result.problem.detail ?? t("exportFailed")), {
          tone: "danger",
        });
    });
  }
  return (
    <div className="grid gap-2">
      <Button variant="outline" disabled={pending} onClick={() => run("project_pdf")}>
        <FileText className="size-4" aria-hidden />
        {t("exportReport")}
      </Button>
      <Button variant="outline" disabled={pending} onClick={() => run("candidates_csv")}>
        <Users className="size-4" aria-hidden />
        {t("exportCandidates")}
      </Button>
    </div>
  );
}
