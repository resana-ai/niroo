"use client";

import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { EmptyState } from "@resana/ui/empty-state";
import { Switch } from "@resana/ui/switch";
import { useToast } from "@resana/ui/toast";
import { Trash2 } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { Panel } from "@/components/settings/panel";
import { removePoolMember, updateBusiness } from "@/lib/actions/settings";
import type { Business, PoolMember } from "@/lib/api/types";
import { formatDate, type Locale } from "@/lib/format";

const BAND_TONE = { strong: "success", possible: "sky" } as const;

export function PoolManager({ business, members }: { business: Business; members: PoolMember[] }) {
  const t = useTranslations("settings.pool");
  const tBand = useTranslations("states.band");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [enabled, setEnabled] = useState(business.pool_enabled);
  const [pending, run] = useTransition();

  function toggle(on: boolean) {
    setEnabled(on);
    run(async () => {
      const result = await updateBusiness({ pool_enabled: on }, business.version);
      if (!result.ok) {
        setEnabled(!on);
        toast.show(result.problem.detail ?? t("failed"), { tone: "danger" });
        return;
      }
      toast.show(on ? t("turnedOn") : t("turnedOff"), { tone: "success" });
    });
  }

  function remove(id: string) {
    run(async () => {
      const result = await removePoolMember(id);
      toast.show(result.ok ? t("removed") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  return (
    <div className="flex flex-col gap-6">
      <Panel title={t("title")} description={t("description")}>
        <Switch
          id="pool-enabled"
          checked={enabled}
          disabled={pending}
          onChange={toggle}
          label={t("toggle")}
          description={t("toggleHint")}
        />
      </Panel>
      <Panel title={t("membersTitle")} description={t("membersBody")}>
        {members.length === 0 ? (
          <EmptyState
            art="people"
            title={t("emptyTitle")}
            description={enabled ? t("emptyOn") : t("emptyOff")}
          />
        ) : (
          <ul className="flex flex-col divide-y divide-line" aria-label={t("membersTitle")}>
            {members.map((member) => (
              <li key={member.id} className="flex items-start gap-3 py-4">
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">{member.display_name}</p>
                  <p className="text-sm text-muted">
                    {member.city ? `${member.role_title} · ${member.city}` : member.role_title}
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs text-muted">
                    {member.band === "strong" || member.band === "possible" ? (
                      <Badge tone={BAND_TONE[member.band]}>{tBand(member.band)}</Badge>
                    ) : null}
                    <span>{t("until", { date: formatDate(member.expires_at, locale, true) })}</span>
                    <span aria-hidden>·</span>
                    <span>
                      {member.last_invited_at
                        ? t("invited", { date: formatDate(member.last_invited_at, locale) })
                        : t("notInvited")}
                    </span>
                  </div>
                </div>
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={t("remove", { name: member.display_name })}
                  disabled={pending}
                  onClick={() => remove(member.id)}
                >
                  <Trash2 className="size-4" aria-hidden />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Panel>
    </div>
  );
}
