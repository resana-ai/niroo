"use client";

import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { Field, Textarea } from "@resana/ui/field";
import { useToast } from "@resana/ui/toast";
import { MessageSquareText, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { Refine } from "@/components/refine";
import { messageCandidate } from "@/lib/actions/owner";

const MESSAGE_LIMIT = 1000;

export function MessageCandidate({
  candidateId,
  disabled,
}: {
  candidateId: string;
  disabled: boolean;
}) {
  const t = useTranslations("candidate.message");
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [pending, start] = useTransition();

  function send() {
    start(async () => {
      const result = await messageCandidate(candidateId, text.trim());
      if (result.ok && result.data.status === "queued") {
        setOpen(false);
        setText("");
        toast.show(t("sent"), { tone: "success" });
      } else if (result.ok) {
        toast.show(t("failed"), { tone: "danger" });
      } else {
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
      }
    });
  }

  return (
    <>
      <Button
        variant="ghost"
        disabled={disabled || pending}
        onClick={() => setOpen(true)}
        title={disabled ? t("noConsent") : undefined}
      >
        <MessageSquareText className="size-4" aria-hidden />
        {t("open")}
      </Button>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title={t("title")}
        description={t("body")}
        footer={
          <>
            <Button variant="ghost" onClick={() => setOpen(false)}>
              <X aria-hidden />
              {t("cancel")}
            </Button>
            <Button
              variant="primary"
              loading={pending}
              disabled={disabled || !text.trim()}
              onClick={send}
            >
              {t("send")}
            </Button>
          </>
        }
      >
        <fieldset disabled={pending}>
          <Field label={t("label")}>
            {(props) => (
              <Textarea
                {...props}
                rows={4}
                maxLength={MESSAGE_LIMIT}
                value={text}
                onChange={(event) => setText(event.target.value)}
              />
            )}
          </Field>
          <Refine
            surface="message"
            field="Message from an employer to one applicant"
            actions={["clearer", "shorten", "friendly", "fix"]}
            value={text}
            maxLength={MESSAGE_LIMIT}
            onChange={setText}
          />
        </fieldset>
      </Dialog>
    </>
  );
}
