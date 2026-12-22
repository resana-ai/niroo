"use client";

import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { Field, Textarea } from "@resana/ui/field";
import { useToast } from "@resana/ui/toast";
import { ArrowUpRight, PartyPopper, Undo2, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { DateField } from "@/components/date-time";
import { Link } from "@/i18n/navigation";
import { decide, undoDecision } from "@/lib/actions/owner";
import { formatShortDate, type Locale } from "@/lib/format";

type Kind = "hire" | "reject" | "advance";

export function CandidateDecision({
  candidateId,
  hireId,
  name,
  status,
  decision,
  closed,
}: {
  candidateId: string;
  hireId: string;
  name: string;
  status: string;
  decision: { id: string; type: string; decided_by: string; decided_at: string } | null;
  closed: boolean;
}) {
  const t = useTranslations("candidate.decide");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [kind, setKind] = useState<Kind | null>(null);
  const [note, setNote] = useState("");
  const [startDate, setStartDate] = useState("");
  const [next, setNext] = useState<{ kind: string; count: number } | null>(null);
  const [pending, start] = useTransition();

  function submit() {
    if (!kind) return;
    start(async () => {
      const result = await decide(candidateId, kind, note, kind === "hire" ? startDate : undefined);
      if (result.ok) {
        setKind(null);
        setNote("");
        setNext(result.data.next);
        toast.show(t(`done.${kind}`, { name }), { tone: "success" });
      } else {
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
      }
    });
  }

  function undo() {
    if (!decision) return;
    start(async () => {
      const result = await undoDecision(decision.id, candidateId);
      toast.show(result.ok ? t("undone") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  if (closed && decision) {
    return (
      <div className="flex flex-wrap items-center gap-3 rounded-control bg-fg/4 px-4 py-2.5 text-sm">
        <span>
          {t(`decided.${decision.type}`, {
            by: decision.decided_by,
            when: formatShortDate(decision.decided_at, locale),
          })}
        </span>
        <button
          type="button"
          disabled={pending}
          onClick={undo}
          className="inline-flex items-center gap-1 font-semibold text-accent hover:underline"
        >
          <Undo2 className="size-4" aria-hidden />
          {t("undo")}
        </button>
        {next ? (
          <Link
            href={`/hires/${hireId}/shortlist`}
            className="font-semibold text-accent hover:underline"
          >
            {t("nextRejections", { count: next.count })}
          </Link>
        ) : null}
      </div>
    );
  }
  if (closed) return null;

  return (
    <>
      <Button variant="primary" onClick={() => setKind("hire")}>
        <PartyPopper className="size-4" aria-hidden />
        {t("hire")}
      </Button>
      {status !== "shortlisted" && status !== "interview_scheduled" && status !== "interviewed" ? (
        <Button variant="outline" onClick={() => setKind("advance")}>
          <ArrowUpRight className="size-4" aria-hidden />
          {t("advance")}
        </Button>
      ) : null}
      <Button variant="ghost" onClick={() => setKind("reject")}>
        <X className="size-4" aria-hidden />
        {t("reject")}
      </Button>
      <Dialog
        open={kind !== null}
        onClose={() => setKind(null)}
        title={kind ? t(`title.${kind}`, { name }) : ""}
        description={kind ? t(`body.${kind}`) : ""}
        footer={
          <>
            <Button variant="ghost" onClick={() => setKind(null)}>
              <X aria-hidden />
              {t("cancel")}
            </Button>
            <Button
              variant={kind === "reject" ? "danger" : "primary"}
              loading={pending}
              onClick={submit}
            >
              {kind ? t(`confirm.${kind}`) : ""}
            </Button>
          </>
        }
      >
        <div className="flex flex-col gap-4">
          {kind === "hire" ? (
            <Field label={t("startDate")} hint={t("startDateHint")}>
              {(props) => (
                <DateField {...props} value={startDate} onChange={(value) => setStartDate(value)} />
              )}
            </Field>
          ) : null}
          <Field label={t("note")} hint={t("noteHint")}>
            {(props) => (
              <Textarea
                {...props}
                rows={3}
                value={note}
                onChange={(event) => setNote(event.target.value)}
              />
            )}
          </Field>
        </div>
      </Dialog>
    </>
  );
}
