"use client";

import { Button } from "@resana/ui/button";
import { Field, Input, Select, Textarea } from "@resana/ui/field";
import { CircleCheck } from "lucide-react";
import { type FormEvent, useState } from "react";
import type { Copy } from "@/lib/copy";
import { captcha, report } from "@/lib/actions/candidate";
import { solve } from "@/lib/pow";

const REASONS = [
  "asks_money",
  "asks_otp",
  "asks_id",
  "fake_business",
  "discriminatory",
  "other",
] as const;
type Reason = (typeof REASONS)[number];

function codeFrom(value: string): string {
  const trimmed = value.trim();
  const match = trimmed.match(/\/(?:j|t)\/([A-Za-z0-9_-]{3,40})/);
  return match?.[1] ?? trimmed;
}

export function ReportForm({ initialCode, text }: { initialCode: string; text: Copy["report"] }) {
  const [code, setCode] = useState(initialCode);
  const [reason, setReason] = useState<Reason>("asks_money");
  const [details, setDetails] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const challenge = await captcha();
      if (!challenge.ok)
        throw new Error(challenge.problem.detail ?? challenge.problem.title ?? text.failed);
      const nonce = await solve(challenge.data.challenge, challenge.data.difficulty);
      const result = await report(codeFrom(code), reason, details.trim(), {
        challenge: challenge.data.challenge,
        nonce,
      });
      if (!result.ok) throw new Error(result.problem.detail ?? result.problem.title ?? text.failed);
      setDone(true);
    } catch (problem) {
      setError(problem instanceof Error ? problem.message : text.failed);
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <div className="flex animate-pop flex-col items-center gap-3 rounded-card border border-line bg-surface p-8 text-center">
        <CircleCheck className="size-12 text-success-700 dark:text-success" aria-hidden />
        <p className="text-lg font-bold">{text.thanks}</p>
        <p className="text-sm leading-7 text-muted">{text.thanksBody}</p>
      </div>
    );
  }

  return (
    <form
      onSubmit={submit}
      className="flex flex-col gap-4 rounded-card border border-line bg-surface p-5 shadow-soft"
    >
      <Field label={text.code} hint={text.codeHint}>
        {(props) => (
          <Input
            {...props}
            dir="ltr"
            className="latin text-start"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            required
          />
        )}
      </Field>
      <Field label={text.reason}>
        {(props) => (
          <Select
            {...props}
            value={reason}
            onChange={(event) => setReason(event.target.value as Reason)}
          >
            {REASONS.map((key) => (
              <option key={key} value={key}>
                {text.reasons[key]}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Field label={text.details}>
        {(props) => (
          <Textarea
            {...props}
            rows={4}
            maxLength={2000}
            value={details}
            onChange={(event) => setDetails(event.target.value)}
          />
        )}
      </Field>
      {error ? (
        <p
          role="alert"
          className="rounded-control bg-red-copper/10 px-3 py-2 text-sm text-red-copper-700 dark:text-red-copper"
        >
          {error}
        </p>
      ) : null}
      <Button type="submit" variant="primary" loading={busy} disabled={!code.trim()}>
        {text.submit}
      </Button>
      <p className="text-xs leading-6 text-muted">{text.note}</p>
    </form>
  );
}
