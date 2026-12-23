"use client";

import { Button } from "@resana/ui/button";
import { Field, Input } from "@resana/ui/field";
import { ArrowLeft, Phone, Smartphone } from "lucide-react";
import { useTranslations } from "next-intl";
import { type FormEvent, type ReactNode, useCallback, useEffect, useRef, useState } from "react";
import { toLatinDigits } from "@/lib/format";

interface FlowState {
  status: string;
  messengers: string[];
  sms: boolean;
  redirect?: string;
}

type Step = "choose" | "code" | "messenger";

async function call<T>(
  url: string,
  init?: RequestInit,
): Promise<{ ok: boolean; status: number; body: T }> {
  const response = await fetch(url, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  const body = (await response.json().catch(() => ({}))) as T;
  return { ok: response.ok, status: response.status, body };
}

export function LoginForm({
  flow,
  identity,
  logos,
}: {
  flow: string;
  identity: string;
  /** Drawn on the server: the logos stay out of the sign-in page's script. */
  logos: Record<string, ReactNode>;
}) {
  const t = useTranslations("login");
  const base = `${identity}/v1/flows/${flow}`;
  const [state, setState] = useState<FlowState | null>(null);
  const [step, setStep] = useState<Step>("choose");
  const [phone, setPhone] = useState("");
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [devCode, setDevCode] = useState<string | null>(null);
  const [link, setLink] = useState<{ url: string; platform: string } | null>(null);
  const polling = useRef<ReturnType<typeof setInterval> | null>(null);

  const absorb = useCallback(
    (result: { ok: boolean; body: FlowState & { detail?: string } }) => {
      if (!result.ok) {
        setError(result.body.detail ?? t("expired"));
        return null;
      }
      setState(result.body);
      if (result.body.status === "done" && result.body.redirect)
        window.location.assign(result.body.redirect);
      return result.body;
    },
    [t],
  );

  const load = useCallback(
    async () => absorb(await call<FlowState & { detail?: string }>(base)),
    [absorb, base],
  );

  useEffect(() => {
    let live = true;
    call<FlowState & { detail?: string }>(base).then((result) => {
      if (live) absorb(result);
    });
    return () => {
      live = false;
      if (polling.current) clearInterval(polling.current);
    };
  }, [absorb, base]);

  async function sendCode(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const result = await call<{ dev_code?: string; detail?: string; title?: string }>(
      `${base}/code`,
      {
        method: "POST",
        body: JSON.stringify({ phone: toLatinDigits(phone) }),
      },
    );
    setBusy(false);
    if (!result.ok) {
      setError(result.body.detail ?? result.body.title ?? t("failed"));
      return;
    }
    setDevCode(result.body.dev_code ?? null);
    setStep("code");
  }

  async function verify(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    const result = await call<{ redirect?: string; detail?: string }>(`${base}/verify`, {
      method: "POST",
      body: JSON.stringify({ code: toLatinDigits(code), name: name || null }),
    });
    if (!result.ok || !result.body.redirect) {
      setBusy(false);
      setError(result.body.detail ?? t("failed"));
      return;
    }
    window.location.assign(result.body.redirect);
  }

  async function messenger(platform: string) {
    setBusy(true);
    setError(null);
    const result = await call<{ url?: string; detail?: string }>(`${base}/messenger`, {
      method: "POST",
      body: JSON.stringify({ platform }),
    });
    setBusy(false);
    if (!result.ok || !result.body.url) {
      setError(result.body.detail ?? t("failed"));
      return;
    }
    setLink({ url: result.body.url, platform });
    setStep("messenger");
    window.open(result.body.url, "_blank", "noopener");
    if (polling.current) clearInterval(polling.current);
    polling.current = setInterval(() => void load(), 2000);
  }

  return (
    <div className="rounded-card border border-line bg-surface p-6 shadow-soft">
      {error ? (
        <p
          role="alert"
          className="mb-4 rounded-control bg-red-copper/10 px-3 py-2 text-sm text-red-copper-700 dark:text-red-copper"
        >
          {error}
        </p>
      ) : null}

      {step === "choose" ? (
        <div className="flex flex-col gap-5">
          {state?.messengers.length ? (
            <div className="flex flex-col gap-2.5">
              {state.messengers.map((platform) => (
                <Button
                  key={platform}
                  size="lg"
                  variant={platform === "telegram" ? "solid" : "outline"}
                  disabled={busy}
                  onClick={() => void messenger(platform)}
                >
                  {logos[platform]}
                  {t(`with.${platform}`)}
                </Button>
              ))}
            </div>
          ) : null}
          {state?.messengers.length && state.sms ? (
            <div className="flex items-center gap-3 text-xs text-muted">
              <span className="h-px flex-1 bg-line" />
              {t("or")}
              <span className="h-px flex-1 bg-line" />
            </div>
          ) : null}
          {state?.sms ? (
            <form onSubmit={sendCode} className="flex flex-col gap-4">
              <Field label={t("phone")} hint={t("phoneHint")}>
                {(props) => (
                  <Input
                    {...props}
                    value={phone}
                    onChange={(event) => setPhone(event.target.value)}
                    inputMode="tel"
                    autoComplete="tel"
                    dir="ltr"
                    placeholder="0912 345 6789"
                    className="latin text-center text-lg tracking-wide"
                    required
                  />
                )}
              </Field>
              <Button type="submit" variant="primary" size="lg" loading={busy}>
                <Smartphone className="size-5" aria-hidden />
                {t("sendCode")}
              </Button>
            </form>
          ) : null}
          {state && !state.sms && !state.messengers.length ? (
            <p className="text-center text-sm text-muted">{t("noChannels")}</p>
          ) : null}
          {!state && !error ? <div className="h-32 animate-pulse rounded-control bg-fg/5" /> : null}
        </div>
      ) : null}

      {step === "code" ? (
        <form onSubmit={verify} className="flex flex-col gap-4">
          <p className="text-sm text-muted">{t("codeSent", { phone })}</p>
          {devCode ? (
            <p className="rounded-control border border-dashed border-copper px-3 py-2 text-sm">
              {t("devCode")} <b className="latin">{devCode}</b>
            </p>
          ) : null}
          <Field label={t("code")}>
            {(props) => (
              <Input
                {...props}
                value={code}
                onChange={(event) => setCode(event.target.value)}
                inputMode="numeric"
                autoComplete="one-time-code"
                dir="ltr"
                maxLength={6}
                className="latin text-center text-2xl tracking-[0.5em]"
                required
                autoFocus
              />
            )}
          </Field>
          <Field label={t("name")} hint={t("nameHint")}>
            {(props) => (
              <Input
                {...props}
                value={name}
                onChange={(event) => setName(event.target.value)}
                autoComplete="name"
              />
            )}
          </Field>
          <Button type="submit" variant="primary" size="lg" loading={busy}>
            {t("verify")}
            <ArrowLeft className="size-5 ltr:rotate-180" aria-hidden />
          </Button>
          <button
            type="button"
            className="text-sm text-muted hover:text-fg"
            onClick={() => setStep("choose")}
          >
            <Phone className="me-1 inline size-4" aria-hidden />
            {t("changePhone")}
          </button>
        </form>
      ) : null}

      {step === "messenger" && link ? (
        <div className="flex flex-col items-center gap-4 text-center">
          <span className="relative grid size-16 place-items-center rounded-full bg-sky/15 text-accent">
            <span className="absolute inset-0 animate-ping rounded-full bg-sky/20" />
            {logos[link.platform]}
          </span>
          <p className="font-semibold">
            {t("waitingMessenger", { platform: t(`platforms.${link.platform}`) })}
          </p>
          <p className="text-sm text-muted">{t("messengerSteps")}</p>
          <a
            href={link.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex h-11 items-center gap-2 rounded-control border border-line px-4 font-semibold hover:bg-fg/5"
          >
            {t("openAgain", { platform: t(`platforms.${link.platform}`) })}
          </a>
          <button
            type="button"
            className="text-sm text-muted hover:text-fg"
            onClick={() => setStep("choose")}
          >
            {t("otherWay")}
          </button>
        </div>
      ) : null}
    </div>
  );
}
