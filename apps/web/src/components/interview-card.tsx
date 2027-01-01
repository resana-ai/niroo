"use client";

import { Avatar } from "@resana/ui/avatar";
import { Badge, type Tone } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { Field } from "@resana/ui/field";
import { useToast } from "@resana/ui/toast";
import {
  CalendarClock,
  Check,
  Download,
  MapPin,
  Phone,
  UserCheck,
  UserX,
  Video,
  X,
} from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { DateField, TimeField } from "@/components/date-time";
import { useReadOnly } from "@/components/read-only";
import { Link } from "@/i18n/navigation";
import { interviewOutcome, rescheduleInterview } from "@/lib/actions/owner";
import type { Interview } from "@/lib/api/types";
import { formatDateTime, type Locale } from "@/lib/format";

const TONES: Record<string, Tone> = {
  proposed: "copper",
  scheduled: "sky",
  confirmed: "success",
  completed: "violet",
  no_show: "danger",
  cancelled: "neutral",
};

const KIND_ICON = { in_person: MapPin, phone: Phone, video: Video } as const;

const tehranClock = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Tehran",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hourCycle: "h23",
});

function localInput(value: string | null): string {
  if (!value) return "";
  const parts = tehranClock.formatToParts(new Date(value));
  const { year, month, day, hour, minute } = Object.fromEntries(
    parts.map((p) => [p.type, p.value]),
  );
  return `${year}-${month}-${day}T${hour}:${minute}`;
}

interface Review {
  action: "move" | "cancel";
  id: string;
  version: number;
}

export function InterviewCard({ interview, now }: { interview: Interview; now: number }) {
  const t = useTranslations("interviews");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [pending, start] = useTransition();
  const readOnly = useReadOnly();
  const [review, setReview] = useState<Review | null>(null);
  const [when, setWhen] = useState("");
  const scheduled = localInput(interview.starts_at);
  const stale = !!review && (review.id !== interview.id || review.version !== interview.version);
  const canMove = !stale && when.length === 16 && when !== scheduled;
  const Icon = KIND_ICON[interview.kind as keyof typeof KIND_ICON] ?? MapPin;
  const started = interview.starts_at ? new Date(interview.starts_at).getTime() <= now : false;
  const open = ["proposed", "scheduled", "confirmed"].includes(interview.status);

  function begin(action: Review["action"]) {
    setWhen(scheduled);
    setReview({ action, id: interview.id, version: interview.version });
  }

  function report(
    result: { ok: boolean; problem?: { detail?: string | null; title?: string } },
    success: string,
  ) {
    toast.show(
      result.ok ? success : (result.problem?.detail ?? result.problem?.title ?? t("failed")),
      {
        tone: result.ok ? "success" : "danger",
      },
    );
  }

  function outcome(attended: boolean) {
    start(async () =>
      report(
        await interviewOutcome(interview.id, attended, interview.hire_id),
        t(attended ? "markedAttended" : "markedNoShow"),
      ),
    );
  }

  function move() {
    if (review?.action !== "move" || !canMove || pending) return;
    start(async () => {
      const result = await rescheduleInterview(
        review.id,
        review.version,
        { starts_at: `${when}:00+03:30` },
        interview.hire_id,
      );
      report(result, t("moved"));
      if (result.ok) setReview(null);
    });
  }

  function cancel() {
    if (review?.action !== "cancel" || stale || pending) return;
    start(async () => {
      const result = await rescheduleInterview(
        review.id,
        review.version,
        { status: "cancelled" },
        interview.hire_id,
      );
      report(result, t("cancelled"));
      setReview(null);
    });
  }

  return (
    <li className="flex flex-col gap-4 rounded-card border border-line bg-surface p-5 shadow-soft">
      <div className="flex items-start gap-3">
        <Avatar name={interview.display_name} size={44} />
        <div className="min-w-0 flex-1">
          <p className="flex flex-wrap items-center gap-2">
            <Link
              href={`/candidates/${interview.candidate_id}`}
              className="font-bold hover:underline"
            >
              {interview.display_name}
            </Link>
            <Badge tone={TONES[interview.status] ?? "neutral"} dot>
              {t.has(`status.${interview.status}`)
                ? t(`status.${interview.status}`)
                : interview.status}
            </Badge>
          </p>
          <p className="mt-1.5 flex items-center gap-1.5 text-sm font-medium">
            <CalendarClock className="size-4 text-muted" aria-hidden />
            {interview.starts_at
              ? formatDateTime(interview.starts_at, locale)
              : t("waitingPick", { count: interview.proposed_slots.length })}
          </p>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-muted">
            <Icon className="size-4" aria-hidden />
            {t(`kinds.${interview.kind}`)}
            {interview.place ? ` · ${interview.place}` : ""}
          </p>
          {interview.meeting_url ? (
            <a
              href={interview.meeting_url}
              target="_blank"
              rel="noopener"
              className="latin mt-1 block truncate text-sm text-accent hover:underline"
            >
              {interview.meeting_url}
            </a>
          ) : null}
          {interview.reschedule_count ? (
            <p className="mt-1 text-xs text-muted">
              {t("rescheduled", { count: interview.reschedule_count })}
            </p>
          ) : null}
        </div>
      </div>
      {open && (!readOnly || interview.starts_at) ? (
        <div className="flex flex-wrap items-center gap-2 border-t border-line pt-4">
          {readOnly ? null : started && interview.status !== "proposed" ? (
            <>
              <Button size="sm" variant="primary" loading={pending} onClick={() => outcome(true)}>
                <UserCheck className="size-4" aria-hidden />
                {t("attended")}
              </Button>
              <Button size="sm" variant="outline" disabled={pending} onClick={() => outcome(false)}>
                <UserX className="size-4" aria-hidden />
                {t("noShow")}
              </Button>
            </>
          ) : interview.starts_at ? (
            <Button size="sm" variant="outline" disabled={pending} onClick={() => begin("move")}>
              <CalendarClock aria-hidden />
              {t("move")}
            </Button>
          ) : null}
          {interview.starts_at ? (
            <a
              href={`/bff/v1/interviews/${interview.id}/ics`}
              className="inline-flex h-9 items-center gap-1.5 rounded-control px-3 text-sm font-semibold hover:bg-fg/5"
            >
              <Download className="size-4" aria-hidden />
              {t("calendar")}
            </a>
          ) : null}
          {readOnly ? null : (
            <Button
              size="sm"
              variant="ghost"
              className="ms-auto text-red-copper-700 dark:text-red-copper"
              disabled={pending}
              onClick={() => begin("cancel")}
            >
              <X aria-hidden />
              {t("cancel")}
            </Button>
          )}
        </div>
      ) : null}
      <Dialog
        open={review?.action === "move"}
        onClose={() => setReview(null)}
        title={t("moveTitle", { name: interview.display_name })}
        description={t("moveBody")}
        footer={
          <>
            <Button variant="ghost" onClick={() => setReview(null)}>
              <Check aria-hidden />
              {t("keep")}
            </Button>
            <Button variant="primary" loading={pending} disabled={!canMove} onClick={move}>
              {t("moveAction")}
            </Button>
          </>
        }
      >
        {stale && review.action === "move" ? <p role="alert">{t("stale")}</p> : null}
        <Field label={t("newTime")} hint={t("tehranTime")}>
          {(props) => (
            <fieldset className="flex min-w-0 flex-col gap-3" disabled={pending || stale}>
              <DateField
                {...props}
                value={when.slice(0, 10)}
                onChange={(day) => setWhen(`${day}T${when.slice(11) || "10:00"}`)}
              />
              <TimeField
                aria-label={t("newTime")}
                value={when.slice(11)}
                onChange={(time) => setWhen(`${when.slice(0, 10)}T${time}`)}
              />
            </fieldset>
          )}
        </Field>
      </Dialog>
      <Dialog
        open={review?.action === "cancel"}
        onClose={() => setReview(null)}
        title={t("cancelTitle")}
        description={t("cancelBody", { name: interview.display_name })}
        footer={
          <>
            <Button variant="ghost" onClick={() => setReview(null)}>
              <Check aria-hidden />
              {t("keep")}
            </Button>
            <Button variant="danger" loading={pending} disabled={stale} onClick={cancel}>
              {t("cancelAction")}
            </Button>
          </>
        }
      >
        {stale && review.action === "cancel" ? <p role="alert">{t("stale")}</p> : null}
      </Dialog>
    </li>
  );
}
