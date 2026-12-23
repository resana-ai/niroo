"use client";

import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { EmptyState } from "@resana/ui/empty-state";
import { Field, Input } from "@resana/ui/field";
import { useToast } from "@resana/ui/toast";
import { Check, Plus, Send, Trash2, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useState, useTransition } from "react";
import { CopyButton } from "@/components/copy-button";
import { CheckoutButton } from "@/components/settings/checkout-button";
import { Panel } from "@/components/settings/panel";
import { createWebhook, deleteWebhook, testWebhook } from "@/lib/actions/settings";
import type { Webhook } from "@/lib/api/types";
import { formatDateTime, type Locale } from "@/lib/format";

const EVENTS = [
  "niroo.hire.started",
  "niroo.job.published",
  "niroo.shortlist.ready",
  "niroo.candidate.status_changed",
  "niroo.hire.completed",
] as const;
type EventName = (typeof EVENTS)[number];

export function WebhooksManager({ webhooks, plus }: { webhooks: Webhook[]; plus: boolean }) {
  const t = useTranslations("settings.webhooks");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [url, setUrl] = useState("");
  const [label, setLabel] = useState("");
  const [events, setEvents] = useState<EventName[]>([...EVENTS]);
  const [secret, setSecret] = useState<string | null>(null);
  const [pending, run] = useTransition();

  if (!plus) {
    return (
      <Panel title={t("title")} description={t("description")}>
        <EmptyState
          art="shield"
          title={t("plusTitle")}
          description={t("plusBody")}
          action={<CheckoutButton product="plus" />}
        />
      </Panel>
    );
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      const result = await createWebhook(url.trim(), events, label.trim());
      if (result.ok) setSecret(result.data.secret);
      else
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
    });
  }

  function test(id: string) {
    run(async () => {
      const result = await testWebhook(id);
      if (!result.ok) {
        toast.show(result.problem.detail ?? t("failed"), { tone: "danger" });
        return;
      }
      toast.show(
        result.data.delivered
          ? t("tested")
          : t("testFailed", { error: result.data.error ?? String(result.data.status) }),
        { tone: result.data.delivered ? "success" : "danger" },
      );
    });
  }

  function remove(id: string) {
    run(async () => {
      const result = await deleteWebhook(id);
      toast.show(result.ok ? t("removed") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  return (
    <Panel
      title={t("title")}
      description={t("description")}
      footer={
        <Button
          variant="primary"
          onClick={() => {
            setSecret(null);
            setUrl("");
            setLabel("");
            setEvents([...EVENTS]);
            setOpen(true);
          }}
        >
          <Plus className="size-4" aria-hidden />
          {t("add")}
        </Button>
      }
    >
      {webhooks.length === 0 ? (
        <EmptyState art="shield" title={t("emptyTitle")} description={t("emptyBody")} />
      ) : (
        <ul className="flex flex-col divide-y divide-line">
          {webhooks.map((hook) => (
            <li key={hook.id} className="flex flex-col gap-3 py-4 sm:flex-row sm:items-start">
              <div className="min-w-0 flex-1">
                <p className="latin truncate font-semibold" dir="ltr">
                  {hook.url}
                </p>
                {hook.description ? <p className="text-sm text-muted">{hook.description}</p> : null}
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {hook.events.map((name) => (
                    <Badge key={name} tone="sky">
                      {t.has(`eventNames.${name}`) ? t(`eventNames.${name}`) : name}
                    </Badge>
                  ))}
                </div>
                <p className="mt-2 text-xs text-muted">
                  {hook.last_delivery_at
                    ? t("lastDelivery", { when: formatDateTime(hook.last_delivery_at, locale) })
                    : t("never")}
                  {hook.failures > 0 ? (
                    <Badge tone="danger" className="ms-2">
                      {t("failing", { count: hook.failures })}
                    </Badge>
                  ) : null}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Button variant="solid" size="sm" disabled={pending} onClick={() => test(hook.id)}>
                  <Send className="size-4" aria-hidden />
                  {t("test")}
                </Button>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={t("remove")}
                  disabled={pending}
                  onClick={() => remove(hook.id)}
                >
                  <Trash2 className="size-4" aria-hidden />
                </Button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title={secret ? t("secretTitle") : t("addTitle")}
        description={secret ? t("secretBody") : t("addBody")}
        footer={
          secret ? (
            <Button variant="primary" onClick={() => setOpen(false)}>
              <Check aria-hidden />
              {t("done")}
            </Button>
          ) : (
            <>
              <Button variant="ghost" onClick={() => setOpen(false)}>
                <X aria-hidden />
                {t("cancel")}
              </Button>
              <Button
                variant="primary"
                type="submit"
                form="add-webhook"
                loading={pending}
                disabled={!url.trim() || events.length === 0}
              >
                {t("create")}
              </Button>
            </>
          )
        }
      >
        {secret ? (
          <div className="flex items-center gap-2 rounded-control bg-fg/4 p-2">
            <code className="latin min-w-0 flex-1 truncate px-2 text-sm">{secret}</code>
            <CopyButton value={secret} />
          </div>
        ) : (
          <form id="add-webhook" onSubmit={submit} className="flex flex-col gap-4">
            <Field label={t("url")} hint={t("urlHint")}>
              {(props) => (
                <Input
                  {...props}
                  type="url"
                  dir="ltr"
                  inputMode="url"
                  value={url}
                  onChange={(event) => setUrl(event.target.value)}
                  required
                />
              )}
            </Field>
            <Field label={t("label")}>
              {(props) => (
                <Input
                  {...props}
                  value={label}
                  maxLength={200}
                  onChange={(event) => setLabel(event.target.value)}
                />
              )}
            </Field>
            <fieldset className="flex flex-col gap-2">
              <legend className="mb-1 text-sm font-medium">{t("events")}</legend>
              <div className="flex flex-wrap gap-1.5">
                {EVENTS.map((name) => {
                  const on = events.includes(name);
                  return (
                    <button
                      key={name}
                      type="button"
                      aria-pressed={on}
                      onClick={() =>
                        setEvents(on ? events.filter((e) => e !== name) : [...events, name])
                      }
                      className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
                        on
                          ? "border-violet bg-violet/12 text-violet-700 dark:text-violet"
                          : "border-line text-muted hover:text-fg"
                      }`}
                    >
                      {t(`eventNames.${name}`)}
                    </button>
                  );
                })}
              </div>
            </fieldset>
          </form>
        )}
      </Dialog>
    </Panel>
  );
}
