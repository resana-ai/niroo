"use client";

import { Badge, type Tone } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { CalendarClock, Check, X } from "lucide-react";
import { useLocale, useNow, useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { Link } from "@/i18n/navigation";
import { CopyButton } from "@/components/copy-button";
import { RequestValues } from "@/components/request-values";
import { confirmRequest, decideApproval } from "@/lib/actions/owner";
import type { Approval } from "@/lib/api/types";
import { formatDateTime, formatNumber, relativeTime, type Locale } from "@/lib/format";

const STATUS_TONES: Record<string, Tone> = {
  pending: "copper",
  approved: "success",
  executed: "success",
  rejected: "danger",
  expired: "neutral",
  superseded: "neutral",
};

interface Invitee {
  candidate_id: string;
  display_name: string;
  slots: { starts_at: string }[];
}

function detailsHref(approval: Approval): string | null {
  const payload = approval.payload ?? {};
  if (approval.action === "agent_request")
    return typeof payload.page === "string" && payload.page ? payload.page : null;
  const candidate = typeof payload.candidate_id === "string" ? payload.candidate_id : null;
  if (candidate) return `/candidates/${candidate}`;
  if (!approval.hire_id) return null;
  if (approval.action === "publish") return `/hires/${approval.hire_id}/ad`;
  if (approval.action === "invite_batch" || approval.action === "invite")
    return `/hires/${approval.hire_id}/shortlist`;
  if (approval.action === "reject_batch") return `/hires/${approval.hire_id}/shortlist`;
  return `/hires/${approval.hire_id}`;
}

export function ApprovalCard({ approval }: { approval: Approval }) {
  const t = useTranslations("approvals");
  const locale = useLocale() as Locale;
  const now = useNow({ updateInterval: 30_000 });
  const toast = useToast();
  const [pending, start] = useTransition();
  const [done, setDone] = useState<string | null>(null);
  const [link, setLink] = useState<string | null>(null);
  const payload = approval.payload ?? {};
  const channels = Array.isArray(payload.channels) ? (payload.channels as string[]) : [];
  const invitees = Array.isArray(payload.candidates) ? (payload.candidates as Invitee[]) : [];
  const rejected = Array.isArray(payload.candidate_ids) ? payload.candidate_ids.length : 0;
  const question = typeof payload.question === "string" ? payload.question : null;
  const answer = typeof payload.answer === "string" ? payload.answer : null;
  const href = detailsHref(approval);
  const role = approval.role_title ?? "";
  const request = approval.action === "agent_request" ? String(payload.name) : null;
  const summary = request
    ? t.has(`request.${request}`)
      ? t(`request.${request}`)
      : request
    : locale === "en" && t.has(`summaries.${approval.action}`)
      ? t(`summaries.${approval.action}`, {
          role,
          count: invitees.length || rejected,
          kind:
            typeof payload.kind === "string" && t.has(`kinds.${payload.kind}`)
              ? t(`kinds.${payload.kind}`)
              : "",
        })
      : approval.summary;
  const open = approval.status === "pending" && !done;

  function act(decision: "approve" | "reject") {
    start(async () => {
      const result =
        request && decision === "approve"
          ? await confirmRequest(approval.id)
          : await decideApproval(approval.id, decision, approval.version);
      if (result.ok) {
        if ("link" in result.data && result.data.link) setLink(String(result.data.link));
        setDone(decision);
        toast.show(t(decision === "approve" ? "approved" : "rejected"), { tone: "success" });
      } else {
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
      }
    });
  }

  return (
    <article
      id={approval.id}
      className={`relative flex flex-col gap-4 rounded-card p-5 shadow-soft transition-opacity ${
        open ? "ring-flow" : "border border-line bg-surface"
      } ${done ? "opacity-60" : ""}`}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="mb-1.5 flex flex-wrap items-center gap-2">
            <Badge tone="copper">
              {t.has(`actions.${approval.action}`)
                ? t(`actions.${approval.action}`)
                : approval.action}
            </Badge>
            {approval.status !== "pending" ? (
              <Badge tone={STATUS_TONES[approval.status] ?? "neutral"}>
                {t.has(`status.${approval.status}`)
                  ? t(`status.${approval.status}`)
                  : approval.status}
              </Badge>
            ) : null}
            {role ? <span className="text-sm text-muted">{role}</span> : null}
          </div>
          <p className="text-pretty font-semibold leading-8">{summary}</p>
          {request ? (
            <RequestValues values={(payload.values ?? {}) as Record<string, unknown>} />
          ) : null}
          {channels.length ? (
            <p className="mt-2 flex flex-wrap gap-1.5">
              {channels.map((channel) => (
                <Badge key={channel} tone="sky">
                  {t.has(`channels.${channel}`) ? t(`channels.${channel}`) : channel}
                </Badge>
              ))}
            </p>
          ) : null}
          {invitees.length ? (
            <ul className="mt-3 flex flex-col gap-2 text-sm">
              {invitees.map((invitee) => (
                <li
                  key={invitee.candidate_id}
                  className="flex flex-wrap items-center gap-x-2 gap-y-1"
                >
                  <span className="font-semibold">{invitee.display_name}</span>
                  {invitee.slots.slice(0, 3).map((slot) => (
                    <span
                      key={slot.starts_at}
                      className="inline-flex items-center gap-1 rounded-full bg-sky/12 px-2 py-0.5 text-xs"
                    >
                      <CalendarClock className="size-3" aria-hidden />
                      {formatDateTime(slot.starts_at, locale)}
                    </span>
                  ))}
                </li>
              ))}
            </ul>
          ) : null}
          {approval.action === "answer_question" && question && answer ? (
            <div className="mt-3 flex flex-col gap-3 text-sm">
              <dl className="flex flex-col gap-3">
                <div>
                  <dt className="text-xs text-muted">{t("answer.question")}</dt>
                  <dd className="mt-0.5 font-medium leading-7">{question}</dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">{t("answer.reply")}</dt>
                  <dd className="mt-0.5 leading-7">{answer}</dd>
                </div>
              </dl>
              {payload.add_to_fact_sheet === true ? (
                <p className="text-xs text-muted">{t("answer.alsoInAd")}</p>
              ) : null}
            </div>
          ) : null}
          {rejected && !invitees.length ? (
            <p className="mt-2 text-sm text-muted">
              {t("rejectCount", { count: formatNumber(rejected, locale) })}
            </p>
          ) : null}
        </div>
        <time className="shrink-0 text-xs text-muted" dateTime={approval.created_at}>
          {relativeTime(approval.created_at, locale, now.getTime())}
        </time>
      </div>
      {done ? (
        <div className="flex flex-col gap-3">
          <p className="text-sm font-semibold text-success-700 dark:text-success">
            {t(done === "approve" ? "approved" : "rejected")}
          </p>
          {link ? (
            <div className="flex items-center gap-2 text-sm">
              <span dir="ltr" className="min-w-0 truncate">
                {link}
              </span>
              <CopyButton value={link} />
            </div>
          ) : null}
        </div>
      ) : open && approval.can_decide ? (
        <div className="flex flex-wrap items-center gap-2">
          <Button variant="primary" loading={pending} onClick={() => act("approve")}>
            <Check className="size-4" aria-hidden />
            {t(request ? "confirm" : "approve")}
          </Button>
          <Button variant="outline" disabled={pending} onClick={() => act("reject")}>
            <X className="size-4" aria-hidden />
            {t(request ? "discard" : "reject")}
          </Button>
          {href ? (
            <Link href={href} className="ms-auto text-sm font-semibold text-accent hover:underline">
              {t("details")}
            </Link>
          ) : null}
        </div>
      ) : open ? (
        <p className="text-sm text-muted">{t("noPower")}</p>
      ) : href ? (
        <Link href={href} className="text-sm font-semibold text-accent hover:underline">
          {t("details")}
        </Link>
      ) : null}
    </article>
  );
}
