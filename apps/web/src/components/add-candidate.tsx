"use client";

import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { Field, Input } from "@resana/ui/field";
import { Switch } from "@resana/ui/switch";
import { useToast } from "@resana/ui/toast";
import { UserPlus, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { type FormEvent, useState, useTransition } from "react";
import { useRouter } from "@/i18n/navigation";
import { addCandidate } from "@/lib/actions/owner";
import { toLatinDigits } from "@/lib/format";

const PHONE = /^(?:\+98|0098|0)?9\d{9}$/;

export function AddCandidate({ hireId }: { hireId: string }) {
  const t = useTranslations("candidates.add");
  const toast = useToast();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [sendLink, setSendLink] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [pending, start] = useTransition();

  function submit(event: FormEvent) {
    event.preventDefault();
    const normalized = toLatinDigits(phone).replace(/[\s-]/g, "");
    if (!PHONE.test(normalized)) {
      setError(t("phoneInvalid"));
      return;
    }
    setError(null);
    start(async () => {
      const result = await addCandidate(hireId, name.trim(), normalized, sendLink);
      if (result.ok) {
        setOpen(false);
        setName("");
        setPhone("");
        toast.show(
          result.data.pendingAction
            ? t("addedNeedsApproval")
            : sendLink
              ? t("addedWithLink")
              : t("added"),
          {
            tone: "success",
          },
        );
        router.push(`/candidates/${result.data.id}`);
      } else {
        setError(result.problem.detail ?? result.problem.title ?? t("failed"));
      }
    });
  }

  return (
    <>
      <Button variant="outline" onClick={() => setOpen(true)}>
        <UserPlus className="size-4" aria-hidden />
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
              type="submit"
              form="add-candidate"
              loading={pending}
              disabled={!name.trim() || !phone.trim()}
            >
              {t("submit")}
            </Button>
          </>
        }
      >
        <form id="add-candidate" onSubmit={submit} className="flex flex-col gap-4">
          <Field label={t("name")}>
            {(props) => (
              <Input
                {...props}
                value={name}
                onChange={(event) => setName(event.target.value)}
                autoComplete="off"
                required
              />
            )}
          </Field>
          <Field label={t("phone")} hint={t("phoneHint")} error={error ?? undefined}>
            {(props) => (
              <Input
                {...props}
                value={phone}
                onChange={(event) => setPhone(event.target.value)}
                inputMode="tel"
                dir="ltr"
                placeholder="0912 345 6789"
                className="latin text-start"
                required
              />
            )}
          </Field>
          <div className="rounded-control bg-fg/4 p-3">
            <Switch
              checked={sendLink}
              onChange={setSendLink}
              label={t("sendLink")}
              description={t("sendLinkHint")}
            />
          </div>
        </form>
      </Dialog>
    </>
  );
}
