"use client";

import { PlatformIcon } from "@resana/ui/platform-icon";
import { Button } from "@resana/ui/button";
import { Field } from "@resana/ui/field";
import { Segmented } from "@resana/ui/segmented";
import { Switch } from "@resana/ui/switch";
import { useToast } from "@resana/ui/toast";
import { Link2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { TimeField } from "@/components/date-time";
import { Panel } from "@/components/settings/panel";
import { linkTokens } from "@/lib/actions/session";
import { saveNotifications } from "@/lib/actions/settings";
import type { components } from "@/lib/api/schema";

type Notifications = components["schemas"]["NotificationsIO"];
type Channel = "web" | "bale" | "telegram";

export function NotificationsForm({ initial }: { initial: Notifications }) {
  const t = useTranslations("settings.notifications");
  const toast = useToast();
  const [form, setForm] = useState({
    preferred_channel: (initial.preferred_channel ?? "web") as Channel,
    quiet_start: initial.quiet_start ?? "22:00",
    quiet_end: initial.quiet_end ?? "08:00",
    digest_enabled: initial.digest_enabled ?? true,
    digest_at: initial.digest_at ?? "09:00",
  });
  const [links, setLinks] = useState<{ bale: string; telegram: string } | null>(null);
  const [pending, run] = useTransition();

  function save() {
    run(async () => {
      const result = await saveNotifications(form);
      toast.show(
        result.ok ? t("saved") : (result.problem.detail ?? result.problem.title ?? t("failed")),
        {
          tone: result.ok ? "success" : "danger",
        },
      );
    });
  }

  function connect() {
    run(async () => {
      const result = await linkTokens();
      if (result.ok) setLinks(result.data);
      else toast.show(result.problem.detail ?? t("failed"), { tone: "danger" });
    });
  }

  return (
    <div className="flex flex-col gap-6">
      <Panel
        title={t("title")}
        description={t("description")}
        footer={
          <Button variant="primary" loading={pending} onClick={save}>
            {t("save")}
          </Button>
        }
      >
        <div className="flex flex-col gap-5">
          <div className="flex flex-col gap-1.5">
            <span className="text-sm font-medium">{t("channel")}</span>
            <Segmented<Channel>
              label={t("channel")}
              value={form.preferred_channel}
              onChange={(value) => setForm({ ...form, preferred_channel: value })}
              options={[
                { value: "web", label: t("channels.web") },
                {
                  value: "bale",
                  label: t("channels.bale"),
                  icon: <PlatformIcon name="bale" size={20} />,
                },
                {
                  value: "telegram",
                  label: t("channels.telegram"),
                  icon: <PlatformIcon name="telegram" size={20} />,
                },
              ]}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label={t("quietStart")} hint={t("quietHint")}>
              {(props) => (
                <TimeField
                  {...props}
                  value={form.quiet_start}
                  onChange={(value) => setForm({ ...form, quiet_start: value })}
                />
              )}
            </Field>
            <Field label={t("quietEnd")}>
              {(props) => (
                <TimeField
                  {...props}
                  value={form.quiet_end}
                  onChange={(value) => setForm({ ...form, quiet_end: value })}
                />
              )}
            </Field>
          </div>
          <Switch
            checked={form.digest_enabled}
            onChange={(on) => setForm({ ...form, digest_enabled: on })}
            label={t("digest")}
            description={t("digestHint")}
          />
          {form.digest_enabled ? (
            <Field label={t("digestAt")} className="sm:w-1/2">
              {(props) => (
                <TimeField
                  {...props}
                  value={form.digest_at}
                  onChange={(value) => setForm({ ...form, digest_at: value })}
                />
              )}
            </Field>
          ) : null}
        </div>
      </Panel>
      <Panel title={t("linkTitle")} description={t("linkBody")}>
        {links ? (
          <div className="flex flex-col gap-3">
            <div className="flex flex-wrap gap-2">
              <a
                href={links.bale}
                target="_blank"
                rel="noopener"
                className="inline-flex h-11 items-center gap-2 rounded-control border border-line bg-surface px-4 font-semibold hover:bg-fg/5"
              >
                <PlatformIcon name="bale" size={26} />
                {t("openBale")}
              </a>
              <a
                href={links.telegram}
                target="_blank"
                rel="noopener"
                className="inline-flex h-11 items-center gap-2 rounded-control border border-line bg-surface px-4 font-semibold hover:bg-fg/5"
              >
                <PlatformIcon name="telegram" size={26} />
                {t("openTelegram")}
              </a>
            </div>
            <p className="text-xs text-muted">{t("linkExpiry")}</p>
          </div>
        ) : (
          <Button variant="outline" loading={pending} onClick={connect}>
            <Link2 className="size-4" aria-hidden />
            {t("makeLinks")}
          </Button>
        )}
      </Panel>
    </div>
  );
}
