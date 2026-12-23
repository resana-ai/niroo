"use client";

import { Button } from "@resana/ui/button";
import { cx } from "@resana/ui/cx";
import { Field, Input } from "@resana/ui/field";
import { Switch } from "@resana/ui/switch";
import { useToast } from "@resana/ui/toast";
import { Eye, Hand, Lightbulb, Rocket } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { TimeField } from "@/components/date-time";
import { Panel } from "@/components/settings/panel";
import { saveAutonomy } from "@/lib/actions/settings";
import type { Autonomy } from "@/lib/api/types";

const PROFILES = [
  { key: "observe", icon: Eye },
  { key: "suggest", icon: Lightbulb },
  { key: "act_with_approval", icon: Hand },
  { key: "autonomous_within_limits", icon: Rocket },
] as const;
const ACTIONS = ["message_ack", "message_reviewing", "invite"] as const;

type Profile = (typeof PROFILES)[number]["key"];
type Action = (typeof ACTIONS)[number];

export function AutonomyForm({ initial }: { initial: Autonomy }) {
  const t = useTranslations("settings.autonomy");
  const toast = useToast();
  const [profile, setProfile] = useState<Profile>(initial.profile ?? "act_with_approval");
  const [actions, setActions] = useState<Set<Action>>(() => new Set(initial.auto_actions ?? []));
  const [caps, setCaps] = useState({
    auto_messages: initial.daily_caps?.auto_messages ?? 50,
    invites: initial.daily_caps?.invites ?? 20,
  });
  const [quiet, setQuiet] = useState({
    start: initial.quiet_hours?.start ?? "21:00",
    end: initial.quiet_hours?.end ?? "08:00",
  });
  const [pending, run] = useTransition();
  const autonomous = profile === "autonomous_within_limits";

  function toggle(action: Action, on: boolean) {
    setActions((current) => {
      const next = new Set(current);
      if (on) next.add(action);
      else next.delete(action);
      return next;
    });
  }

  function save() {
    run(async () => {
      const result = await saveAutonomy({
        profile,
        auto_actions: [...actions],
        daily_caps: caps,
        quiet_hours: quiet,
      });
      toast.show(
        result.ok ? t("saved") : (result.problem.detail ?? result.problem.title ?? t("failed")),
        {
          tone: result.ok ? "success" : "danger",
        },
      );
    });
  }

  return (
    <div className="flex flex-col gap-6">
      <Panel title={t("title")} description={t("description")}>
        <div role="radiogroup" aria-label={t("title")} className="grid gap-3 sm:grid-cols-2">
          {PROFILES.map(({ key, icon: Icon }) => {
            const selected = profile === key;
            return (
              <button
                key={key}
                type="button"
                role="radio"
                aria-checked={selected}
                onClick={() => setProfile(key)}
                className={cx(
                  "flex flex-col gap-2 rounded-card border p-4 text-start transition",
                  selected
                    ? "border-transparent ring-flow shadow-soft"
                    : "border-line hover:border-fg/20",
                )}
              >
                <span className="flex items-center gap-2 font-bold">
                  <Icon
                    className={cx(
                      "size-5",
                      selected ? "text-violet-700 dark:text-violet" : "text-muted",
                    )}
                    aria-hidden
                  />
                  {t(`profiles.${key}.title`)}
                  {key === "act_with_approval" ? (
                    <span className="text-xs font-medium text-muted">{t("recommended")}</span>
                  ) : null}
                </span>
                <span className="text-sm leading-7 text-muted">{t(`profiles.${key}.body`)}</span>
              </button>
            );
          })}
        </div>
        <p className="mt-4 rounded-control bg-fg/4 p-3 text-sm leading-7 text-muted">
          {t("always")}
        </p>
      </Panel>

      <Panel
        title={t("autoTitle")}
        description={autonomous ? t("autoBody") : t("autoOnlyAutonomous")}
        footer={
          <Button variant="primary" loading={pending} onClick={save}>
            {t("save")}
          </Button>
        }
      >
        <div className={cx("flex flex-col gap-4", !autonomous && "opacity-60")}>
          {ACTIONS.map((action) => (
            <Switch
              key={action}
              checked={actions.has(action)}
              onChange={(on) => toggle(action, on)}
              label={t(`actions.${action}.title`)}
              description={t(`actions.${action}.body`)}
              disabled={!autonomous}
            />
          ))}
          <div className="grid gap-4 border-t border-line pt-4 sm:grid-cols-2">
            <Field label={t("capMessages")} hint={t("capMessagesHint")}>
              {(props) => (
                <Input
                  {...props}
                  type="number"
                  min={0}
                  max={200}
                  value={caps.auto_messages}
                  disabled={!autonomous}
                  onChange={(event) =>
                    setCaps({ ...caps, auto_messages: Number(event.target.value) })
                  }
                />
              )}
            </Field>
            <Field label={t("capInvites")} hint={t("capInvitesHint")}>
              {(props) => (
                <Input
                  {...props}
                  type="number"
                  min={0}
                  max={50}
                  value={caps.invites}
                  disabled={!autonomous}
                  onChange={(event) => setCaps({ ...caps, invites: Number(event.target.value) })}
                />
              )}
            </Field>
            <Field label={t("quietStart")} hint={t("quietHint")}>
              {(props) => (
                <TimeField
                  {...props}
                  value={quiet.start}
                  onChange={(value) => setQuiet({ ...quiet, start: value })}
                />
              )}
            </Field>
            <Field label={t("quietEnd")}>
              {(props) => (
                <TimeField
                  {...props}
                  value={quiet.end}
                  onChange={(value) => setQuiet({ ...quiet, end: value })}
                />
              )}
            </Field>
          </div>
        </div>
      </Panel>
    </div>
  );
}
