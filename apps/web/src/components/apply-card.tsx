"use client";

import { SectionTitle } from "@resana/ui/section-title";
import { Button } from "@resana/ui/button";
import { Field, Input } from "@resana/ui/field";
import { Progress } from "@resana/ui/progress";
import { ClipboardPen, ShieldCheck } from "lucide-react";
import { useRouter } from "next/navigation";
import { type FormEvent, type ReactNode, useState } from "react";
import type { Copy } from "@/lib/copy";
import { apply, captcha } from "@/lib/actions/candidate";
import { toLatinDigits } from "@/lib/format";
import { solve } from "@/lib/pow";

const PHONE = /^(?:\+98|0098|0)?9\d{9}$/;

export function ApplyCard({
  code,
  open,
  bale,
  telegram,
  text,
  logos,
}: {
  code: string;
  open: boolean;
  bale: string;
  telegram: string;
  text: Copy["job"]["apply"];
  /** Drawn on the server: the logos stay out of the public page's script. */
  logos: { bale: ReactNode; telegram: ReactNode };
}) {
  const router = useRouter();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [stage, setStage] = useState<"idle" | "proving" | "sending">("idle");
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const normalized = toLatinDigits(phone).replace(/[\s-]/g, "");
    if (normalized && !PHONE.test(normalized)) {
      setError(text.phoneInvalid);
      return;
    }
    setError(null);
    setStage("proving");
    try {
      const challenge = await captcha();
      if (!challenge.ok)
        throw new Error(challenge.problem.detail ?? challenge.problem.title ?? text.failed);
      const expected = 2 ** challenge.data.difficulty;
      const nonce = await solve(challenge.data.challenge, challenge.data.difficulty, {
        onProgress: (tries) => setProgress(Math.min(95, Math.round((tries / expected) * 60))),
      });
      setProgress(100);
      setStage("sending");
      const result = await apply(code, name.trim(), normalized || null, {
        challenge: challenge.data.challenge,
        nonce,
      });
      if (!result.ok) throw new Error(result.problem.detail ?? result.problem.title ?? text.failed);
      router.push(`/c/${result.data.token}`);
    } catch (problem) {
      setStage("idle");
      setProgress(0);
      setError(problem instanceof Error ? problem.message : text.failed);
    }
  }

  if (!open) {
    return (
      <section className="rounded-card border border-line bg-surface p-5 text-center">
        <p className="font-bold">{text.closedTitle}</p>
        <p className="mt-1 text-sm text-muted">{text.closedBody}</p>
      </section>
    );
  }

  return (
    <section className="animate-rise rounded-card p-5 shadow-glow ring-flow sm:p-6">
      <SectionTitle className="text-lg font-bold" icon={<ClipboardPen aria-hidden />}>
        {text.title}
      </SectionTitle>
      <p className="mt-1 text-sm leading-7 text-muted">{text.body}</p>
      <form onSubmit={submit} className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
        <Field label={text.name}>
          {(props) => (
            <Input
              {...props}
              value={name}
              autoComplete="name"
              onChange={(event) => setName(event.target.value)}
              required
              minLength={2}
            />
          )}
        </Field>
        <Field label={text.phone}>
          {(props) => (
            <Input
              {...props}
              value={phone}
              inputMode="tel"
              autoComplete="tel"
              dir="ltr"
              className="latin text-start"
              placeholder={text.phonePlaceholder}
              onChange={(event) => setPhone(event.target.value)}
            />
          )}
        </Field>
        <Button
          type="submit"
          variant="primary"
          size="lg"
          loading={stage !== "idle"}
          disabled={name.trim().length < 2}
        >
          {text.start}
        </Button>
      </form>
      {stage !== "idle" ? (
        <div className="mt-3 flex flex-col gap-1.5">
          <Progress value={progress} label={text.proving} />
          <p className="text-xs text-muted">{stage === "proving" ? text.proving : text.sending}</p>
        </div>
      ) : null}
      {error ? (
        <p
          role="alert"
          className="mt-3 rounded-control bg-red-copper/10 px-3 py-2 text-sm text-red-copper-700 dark:text-red-copper"
        >
          {error}
        </p>
      ) : null}
      <p className="mt-4 flex items-start gap-2 text-xs leading-6 text-muted">
        <ShieldCheck
          className="mt-0.5 size-4 shrink-0 text-success-700 dark:text-success"
          aria-hidden
        />
        {text.privacy}
      </p>
      <p className="mt-2 text-xs leading-6 text-muted">{text.already}</p>
      <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-line pt-4 text-sm">
        <span className="text-muted">{text.orMessenger}</span>
        <a
          href={bale}
          className="inline-flex h-10 items-center gap-2 rounded-full border border-line bg-surface ps-1.5 pe-3.5 font-semibold hover:bg-fg/5"
        >
          {logos.bale}
          {text.bale}
        </a>
        <a
          href={telegram}
          className="inline-flex h-10 items-center gap-2 rounded-full border border-line bg-surface ps-1.5 pe-3.5 font-semibold hover:bg-fg/5"
        >
          {logos.telegram}
          {text.telegram}
        </a>
      </div>
    </section>
  );
}
