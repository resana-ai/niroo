import { Badge, type Tone } from "@resana/ui/badge";
import { useTranslations } from "next-intl";

const HIRE_TONES: Record<string, Tone> = {
  intake: "neutral",
  salary: "neutral",
  ad_draft: "copper",
  awaiting_publish_approval: "copper",
  published: "sky",
  collecting: "sky",
  screening: "violet",
  shortlist_ready: "flow",
  interviewing: "violet",
  deciding: "violet",
  paused: "neutral",
  completed: "success",
  cancelled: "danger",
};

const CANDIDATE_TONES: Record<string, Tone> = {
  new: "neutral",
  screening: "sky",
  screened: "violet",
  shortlisted: "flow",
  interview_scheduled: "copper",
  interviewed: "copper",
  hired: "success",
  rejected: "danger",
  withdrawn: "neutral",
};

const BAND_TONES: Record<string, Tone> = {
  strong: "success",
  good: "sky",
  possible: "copper",
  weak: "neutral",
};

export function HireState({ state }: { state: string }) {
  const t = useTranslations("states.hire");
  return (
    <Badge tone={HIRE_TONES[state] ?? "neutral"} dot={state !== "shortlist_ready"}>
      {t.has(state) ? t(state) : state}
    </Badge>
  );
}

export function CandidateStatus({ status }: { status: string }) {
  const t = useTranslations("states.candidate");
  return (
    <Badge tone={CANDIDATE_TONES[status] ?? "neutral"} dot>
      {t.has(status) ? t(status) : status}
    </Badge>
  );
}

export function Band({ band }: { band: string | null | undefined }) {
  const t = useTranslations("states.band");
  if (!band) return null;
  return <Badge tone={BAND_TONES[band] ?? "neutral"}>{t.has(band) ? t(band) : band}</Badge>;
}
