"use client";

import { Button } from "@resana/ui/button";
import { Field, Input } from "@resana/ui/field";
import { Segmented } from "@resana/ui/segmented";
import { CalendarClock, CalendarPlus, Check } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { Link } from "@/i18n/navigation";
import { proposeSlots } from "@/lib/actions/owner";
import type { ProposeOut } from "@/lib/api/types";
import { formatDateTime, formatNumber, type Locale } from "@/lib/format";

type Kind = "in_person" | "phone" | "video";

export function InterviewPlanner({
  hireId,
  invited,
}: {
  hireId: string;
  invited: { id: string; name: string }[];
}) {
  const t = useTranslations("interviews.plan");
  const locale = useLocale() as Locale;
  const [kind, setKind] = useState<Kind>("in_person");
  const [place, setPlace] = useState("");
  const [meetingUrl, setMeetingUrl] = useState("");
  const [result, setResult] = useState<ProposeOut | null>(null);
  const [error, setError] = useState<{ code?: string; text: string } | null>(null);
  const [pending, start] = useTransition();

  function propose() {
    setError(null);
    start(async () => {
      const out = await proposeSlots(
        hireId,
        kind,
        invited.map((person) => person.id),
        kind === "in_person" ? place : undefined,
        kind === "video" ? meetingUrl : undefined,
      );
      if (out.ok) setResult(out.data);
      else
        setError({
          code: out.problem.code,
          text: out.problem.detail ?? out.problem.title ?? t("failed"),
        });
    });
  }

  return (
    <section className="rounded-card border border-line bg-surface p-5 shadow-soft">
      <p className="flex items-center gap-2 font-bold">
        <CalendarPlus className="size-5 text-accent" aria-hidden />
        {t("title")}
      </p>
      {result ? (
        <div className="mt-4 flex flex-col gap-4">
          <p className="flex items-start gap-2 rounded-control bg-success/10 p-3 text-sm font-medium leading-7 text-success-700 dark:text-success">
            <Check className="mt-1 size-4 shrink-0" aria-hidden />
            {result.approval_id ? t("sentForApproval") : t("sent")}
          </p>
          <ul className="flex flex-col gap-3">
            {result.proposals.map((proposal) => (
              <li key={proposal.candidate_id} className="text-sm">
                <p className="font-semibold">{proposal.display_name}</p>
                <ul className="mt-1 flex flex-wrap gap-1.5">
                  {proposal.slots.map((slot) => (
                    <li
                      key={slot.starts_at}
                      className="rounded-full bg-sky/12 px-2.5 py-1 text-xs font-medium"
                    >
                      <CalendarClock className="me-1 inline size-3.5" aria-hidden />
                      {formatDateTime(slot.starts_at, locale)}
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
          <details className="rounded-control bg-fg/4 p-3 text-sm">
            <summary className="cursor-pointer font-semibold">{t("inviteText")}</summary>
            <p className="mt-2 whitespace-pre-line leading-7 text-muted">{result.invite_text}</p>
          </details>
          {result.approval_id ? (
            <Link href="/approvals" className="text-sm font-semibold text-accent hover:underline">
              {t("openApprovals")}
            </Link>
          ) : null}
        </div>
      ) : (
        <div className="mt-3 flex flex-col gap-4">
          <p className="text-sm leading-7 text-muted">
            {invited.length
              ? t("body", {
                  count: formatNumber(invited.length, locale),
                  names: invited.map((person) => person.name).join(", "),
                })
              : t("pickFirst")}
          </p>
          <Segmented<Kind>
            label={t("kind")}
            value={kind}
            onChange={setKind}
            options={[
              { value: "in_person", label: t("kinds.in_person") },
              { value: "phone", label: t("kinds.phone") },
              { value: "video", label: t("kinds.video") },
            ]}
          />
          {kind === "in_person" ? (
            <Field label={t("place")} hint={t("placeHint")}>
              {(props) => (
                <Input
                  {...props}
                  value={place}
                  onChange={(event) => setPlace(event.target.value)}
                />
              )}
            </Field>
          ) : null}
          {kind === "video" ? (
            <Field label={t("meetingUrl")} hint={t("meetingUrlHint")}>
              {(props) => (
                <Input
                  {...props}
                  type="url"
                  dir="ltr"
                  className="latin text-start"
                  placeholder="https://"
                  value={meetingUrl}
                  onChange={(event) => setMeetingUrl(event.target.value)}
                />
              )}
            </Field>
          ) : null}
          {error ? (
            <p
              role="alert"
              className="rounded-control bg-red-copper/10 px-3 py-2 text-sm text-red-copper-700 dark:text-red-copper"
            >
              {error.text}
              {error.code === "NIROO_AVAILABILITY_REQUIRED" ||
              error.code === "NIROO_SLOT_UNAVAILABLE" ? (
                <Link href="/settings/availability" className="ms-2 font-bold underline">
                  {t("setAvailability")}
                </Link>
              ) : null}
            </p>
          ) : null}
          <Button variant="primary" disabled={!invited.length} loading={pending} onClick={propose}>
            {t("propose")}
          </Button>
          <p className="text-xs leading-6 text-muted">{t("hint")}</p>
        </div>
      )}
    </section>
  );
}
