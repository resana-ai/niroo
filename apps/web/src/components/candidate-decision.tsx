"use client";

import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { Field, Textarea } from "@resana/ui/field";
import { useToast } from "@resana/ui/toast";
import { ArrowUpRight, PartyPopper, Undo2, X } from "lucide-react";
import { useLocale, useNow, useTranslations } from "next-intl";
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
  booked,
}: {
  candidateId: string;
  hireId: string;
  name: string;
  status: string;
  decision: {
    id: string;
    type: string;
    decided_by: string;
    decided_at: string;
    undoable_until: string | null;
  } | null;
  closed: boolean;
  booked: boolean;
}) {
  const t = useTranslations("candidate.decide");
  const locale = useLocale() as Locale;
  const now = useNow({ updateInterval: 10_000 });
  const toast = useToast();
  const [kind, setKind] = useState<Kind | null>(null);
  const [note, setNote] = useState("");
  const [startDate, setStartDate] = useState("");
  const [next, setNext] = useState<{ kind: string; count: number } | null>(null);
  const [pending, start] = useTransition();

  function dismiss() {
    setKind(null);
    setNote("");
    setStartDate("");
  }

  function submit() {
    if (!kind) return;
    start(async () => {
      const result = await decide(candidateId, kind, note, kind === "hire" ? startDate : undefined);
      if (result.ok) {
        dismiss();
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

  if (
    closed &&
    decision &&
    ((status === "hired" && decision.type === "hire") ||
      (status === "rejected" && decision.type === "reject"))
  ) {
    return (
      <div className="flex flex-wrap items-center gap-3 rounded-control bg-fg/4 px-4 py-2.5 text-sm">
        <span>
          {t(`decided.${decision.type}`, {
            by: decision.decided_by,
            when: formatShortDate(decision.decided_at, locale),
          })}
        </span>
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
  if (closed || !["screened", "shortlisted", "interview_scheduled", "interviewed"].includes(status))
    return null;

  const canHire =
    status === "interviewed" || (booked && ["shortlisted", "interview_scheduled"].includes(status));
  const canUndo =
    status === "shortlisted" &&
    decision?.type === "advance" &&
    decision.undoable_until &&
    Date.parse(decision.undoable_until) > now.getTime();

  return (
    <>
      {canHire ? (
        <Button variant="primary" disabled={pending} onClick={() => setKind("hire")}>
          <PartyPopper className="size-4" aria-hidden />
          {t("hire")}
        </Button>
      ) : null}
      {status === "screened" ? (
        <Button variant="outline" disabled={pending} onClick={() => setKind("advance")}>
          <ArrowUpRight className="size-4" aria-hidden />
          {t("advance")}
        </Button>
      ) : null}
      {canUndo ? (
        <Button variant="outline" loading={pending} onClick={undo}>
          <Undo2 className="size-4" aria-hidden />
          {t("undo")}
        </Button>
      ) : null}
      <Button variant="ghost" disabled={pending} onClick={() => setKind("reject")}>
        <X className="size-4" aria-hidden />
        {t("reject")}
      </Button>
      <Dialog
        open={kind !== null}
        onClose={dismiss}
        title={kind ? t(`title.${kind}`, { name }) : ""}
        description={kind ? t(`body.${kind}`) : ""}
        footer={
          <>
            <Button variant="ghost" onClick={dismiss}>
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
        <fieldset className="flex flex-col gap-4" disabled={pending}>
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
                maxLength={1000}
                value={note}
                onChange={(event) => setNote(event.target.value)}
              />
            )}
          </Field>
        </fieldset>
      </Dialog>
    </>
  );
}
