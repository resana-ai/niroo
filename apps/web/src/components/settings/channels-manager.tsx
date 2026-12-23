"use client";

import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { Field, Input } from "@resana/ui/field";
import { Segmented } from "@resana/ui/segmented";
import { PlatformIcon } from "@resana/ui/platform-icon";
import { useToast } from "@resana/ui/toast";
import { Radio, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { type FormEvent, useState, useTransition } from "react";
import { Panel } from "@/components/settings/panel";
import { connectChannel, disconnectChannel } from "@/lib/actions/settings";
import type { Channel } from "@/lib/api/types";

export function ChannelsManager({
  channels,
  bots,
}: {
  channels: Channel[];
  bots: { bale: string; telegram: string };
}) {
  const t = useTranslations("settings.channels");
  const toast = useToast();
  const [platform, setPlatform] = useState<"bale" | "telegram">("bale");
  const [handle, setHandle] = useState("");
  const [title, setTitle] = useState("");
  const [pending, run] = useTransition();

  function connect(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      const result = await connectChannel(platform, handle.trim().replace(/^@/, ""), title.trim());
      if (result.ok) {
        setHandle("");
        setTitle("");
        toast.show(t("connected"), { tone: "success" });
      } else {
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
      }
    });
  }

  function disconnect(id: string) {
    run(async () => {
      const result = await disconnectChannel(id);
      toast.show(result.ok ? t("disconnected") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  return (
    <div className="flex flex-col gap-6">
      <Panel title={t("title")} description={t("description")}>
        {channels.length ? (
          <ul className="flex flex-col divide-y divide-line">
            {channels.map((channel) => (
              <li key={channel.id} className="flex items-center gap-3 py-3">
                <span className="grid size-10 place-items-center rounded-full bg-sky/12 text-accent">
                  <Radio className="size-5" aria-hidden />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">{channel.title || channel.handle}</p>
                  <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
                    <span className="latin">@{channel.handle}</span>
                    <span>{t(`platforms.${channel.platform}`)}</span>
                    <Badge tone={channel.bot_is_admin ? "success" : "copper"} dot>
                      {channel.bot_is_admin ? t("botAdmin") : t("botNotAdmin")}
                    </Badge>
                  </p>
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={t("disconnect")}
                  disabled={pending}
                  onClick={() => disconnect(channel.id)}
                >
                  <Trash2 className="size-4" aria-hidden />
                </Button>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted">{t("none")}</p>
        )}
      </Panel>
      <form onSubmit={connect}>
        <Panel
          title={t("connectTitle")}
          description={t("connectBody")}
          footer={
            <Button type="submit" variant="primary" loading={pending} disabled={!handle.trim()}>
              {t("connect")}
            </Button>
          }
        >
          <div className="flex flex-col gap-4">
            <Segmented
              label={t("platform")}
              value={platform}
              onChange={setPlatform}
              options={[
                {
                  value: "bale",
                  label: t("platforms.bale"),
                  icon: <PlatformIcon name="bale" size={20} />,
                },
                {
                  value: "telegram",
                  label: t("platforms.telegram"),
                  icon: <PlatformIcon name="telegram" size={20} />,
                },
              ]}
            />
            <ol className="list-inside list-decimal text-sm leading-8 text-muted">
              <li>{t("steps.create")}</li>
              <li>{t("steps.admin", { bot: `@${bots[platform]}` })}</li>
              <li>{t("steps.handle")}</li>
            </ol>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("handle")} hint={t("handleHint")}>
                {(props) => (
                  <Input
                    {...props}
                    dir="ltr"
                    className="latin text-start"
                    placeholder="@my_cafe_jobs"
                    value={handle}
                    onChange={(event) => setHandle(event.target.value)}
                  />
                )}
              </Field>
              <Field label={t("name")}>
                {(props) => (
                  <Input
                    {...props}
                    value={title}
                    onChange={(event) => setTitle(event.target.value)}
                  />
                )}
              </Field>
            </div>
          </div>
        </Panel>
      </form>
    </div>
  );
}
