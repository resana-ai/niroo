"use client";

import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { Field, Input, Textarea } from "@resana/ui/field";
import { useToast } from "@resana/ui/toast";
import { BellOff, Check, Download, LogOut, ShieldCheck, Trash2, UserRound, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { askHuman, dataRequest, dataVerify, leave } from "@/lib/actions/candidate";
import { toLatinDigits } from "@/lib/format";

type Kind = "erase" | "export";

export function CandidatePrivacy({
  token,
  canWithdraw,
  unsubscribed,
}: {
  token: string;
  canWithdraw: boolean;
  unsubscribed: boolean;
}) {
  const t = useTranslations("me.privacy");
  const toast = useToast();
  const [pending, start] = useTransition();
  const [human, setHuman] = useState(false);
  const [note, setNote] = useState("");
  const [data, setData] = useState<{ kind: Kind; otpId: string; masked: string } | null>(null);
  const [code, setCode] = useState("");
  const [exported, setExported] = useState<string | null>(null);
  const [confirmLeave, setConfirmLeave] = useState(false);

  function fail(problem: { detail?: string | null; title?: string }) {
    toast.show(problem.detail ?? problem.title ?? t("failed"), { tone: "danger" });
  }

  function request(kind: Kind) {
    start(async () => {
      const result = await dataRequest(token, kind);
      if (result.ok) setData({ kind, ...result.data });
      else fail(result.problem);
    });
  }

  function verify() {
    if (!data) return;
    start(async () => {
      const result = await dataVerify(token, data.kind, data.otpId, toLatinDigits(code.trim()));
      if (!result.ok) return fail(result.problem);
      setCode("");
      if (data.kind === "export") {
        setExported(JSON.stringify(result.data, null, 2));
      } else {
        setData(null);
        toast.show(t("erased"), { tone: "success" });
        window.location.reload();
      }
    });
  }

  return (
    <section className="rounded-card border border-line bg-surface p-5">
      <p className="flex items-center gap-2 font-bold">
        <ShieldCheck className="size-5 text-success-700 dark:text-success" aria-hidden />
        {t("title")}
      </p>
      <p className="mt-1 text-sm leading-7 text-muted">{t("body")}</p>
      <div className="mt-4 flex flex-wrap gap-2">
        <Button variant="outline" size="sm" onClick={() => setHuman(true)}>
          <UserRound className="size-4" aria-hidden />
          {t("human")}
        </Button>
        <Button variant="ghost" size="sm" disabled={pending} onClick={() => request("export")}>
          <Download className="size-4" aria-hidden />
          {t("export")}
        </Button>
        <Button variant="ghost" size="sm" disabled={pending} onClick={() => request("erase")}>
          <Trash2 className="size-4" aria-hidden />
          {t("erase")}
        </Button>
        {!unsubscribed ? (
          <Button
            variant="ghost"
            size="sm"
            disabled={pending}
            onClick={() =>
              start(async () => {
                const result = await leave(token, "unsubscribe");
                if (result.ok) toast.show(t("unsubscribed"), { tone: "success" });
                else fail(result.problem);
              })
            }
          >
            <BellOff className="size-4" aria-hidden />
            {t("unsubscribe")}
          </Button>
        ) : null}
        {canWithdraw ? (
          <Button
            variant="ghost"
            size="sm"
            className="text-red-copper-700 dark:text-red-copper"
            onClick={() => setConfirmLeave(true)}
          >
            <LogOut className="size-4" aria-hidden />
            {t("withdraw")}
          </Button>
        ) : null}
      </div>

      <Dialog
        open={human}
        onClose={() => setHuman(false)}
        title={t("humanTitle")}
        description={t("humanBody")}
        footer={
          <>
            <Button variant="ghost" onClick={() => setHuman(false)}>
              <X aria-hidden />
              {t("cancel")}
            </Button>
            <Button
              variant="primary"
              loading={pending}
              disabled={!note.trim()}
              onClick={() =>
                start(async () => {
                  const result = await askHuman(token, note.trim());
                  if (!result.ok) return fail(result.problem);
                  setHuman(false);
                  setNote("");
                  toast.show(t("humanSent"), { tone: "success" });
                })
              }
            >
              {t("send")}
            </Button>
          </>
        }
      >
        <Field label={t("humanLabel")}>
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
      </Dialog>

      <Dialog
        open={data !== null}
        onClose={() => {
          setData(null);
          setExported(null);
        }}
        title={data?.kind === "erase" ? t("eraseTitle") : t("exportTitle")}
        description={exported ? t("exportReady") : t("otpBody", { phone: data?.masked ?? "" })}
        footer={
          exported ? (
            <a
              href={`data:application/json;charset=utf-8,${encodeURIComponent(exported)}`}
              download="niroo-my-data.json"
              className="inline-flex h-11 items-center gap-2 rounded-control bg-flow px-4 font-semibold text-white"
            >
              <Download className="size-4" aria-hidden />
              {t("download")}
            </a>
          ) : (
            <Button
              variant={data?.kind === "erase" ? "danger" : "primary"}
              loading={pending}
              disabled={code.trim().length < 4}
              onClick={verify}
            >
              {data?.kind === "erase" ? t("eraseConfirm") : t("verify")}
            </Button>
          )
        }
      >
        {exported ? (
          <pre className="latin max-h-64 overflow-auto rounded-control bg-fg/4 p-3 text-xs">
            {exported}
          </pre>
        ) : (
          <Field label={t("otp")}>
            {(props) => (
              <Input
                {...props}
                inputMode="numeric"
                autoComplete="one-time-code"
                dir="ltr"
                className="latin text-center tracking-[0.4em]"
                value={code}
                onChange={(event) => setCode(event.target.value)}
              />
            )}
          </Field>
        )}
      </Dialog>

      <Dialog
        open={confirmLeave}
        onClose={() => setConfirmLeave(false)}
        title={t("withdrawTitle")}
        description={t("withdrawBody")}
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmLeave(false)}>
              <Check aria-hidden />
              {t("stay")}
            </Button>
            <Button
              variant="danger"
              loading={pending}
              onClick={() =>
                start(async () => {
                  const result = await leave(token, "withdraw");
                  setConfirmLeave(false);
                  if (result.ok) {
                    toast.show(t("withdrawn"), { tone: "success" });
                    window.location.reload();
                  } else fail(result.problem);
                })
              }
            >
              {t("withdrawConfirm")}
            </Button>
          </>
        }
      />
    </section>
  );
}
