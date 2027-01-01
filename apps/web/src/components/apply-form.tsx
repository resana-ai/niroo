"use client";

import { Button } from "@resana/ui/button";
import { Progress } from "@resana/ui/progress";
import { useRouter } from "next/navigation";
import { type FormEvent, type ReactNode, useCallback, useState } from "react";
import type { Copy } from "@/lib/copy";
import { apply, captcha } from "@/lib/actions/candidate";
import { toLatinDigits } from "@/lib/format";
import { solve } from "@/lib/pow";

const PHONE = /^(?:\+98|0098|0)?9\d{9}$/;

export function ApplyForm({
  code,
  text,
  children,
}: {
  code: string;
  text: Pick<Copy["job"]["apply"], "phoneInvalid" | "failed" | "start" | "proving" | "sending">;
  children: ReactNode;
}) {
  const router = useRouter();
  const [ready, setReady] = useState(false);
  // Read the actual input on hydration as well, including text typed before scripts loaded.
  const checkName = useCallback((form: HTMLFormElement | null) => {
    if (!form) return;
    const input = form.elements.namedItem("name");
    setReady(input instanceof HTMLInputElement && input.value.trim().length >= 2);
  }, []);
  const [stage, setStage] = useState<"idle" | "proving" | "sending">("idle");
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (stage !== "idle") return;
    const values = new FormData(event.currentTarget);
    const name = String(values.get("name") ?? "").trim();
    if (name.length < 2) return;
    const phone = String(values.get("phone") ?? "");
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
      const result = await apply(code, name, normalized || null, {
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

  return (
    <>
      <form
        ref={checkName}
        method="post"
        onChange={(event) => checkName(event.currentTarget)}
        onSubmit={submit}
        className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end"
      >
        {children}
        <Button
          type="submit"
          variant="primary"
          size="lg"
          loading={stage !== "idle"}
          disabled={!ready}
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
    </>
  );
}
