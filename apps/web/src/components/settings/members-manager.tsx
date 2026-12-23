"use client";

import { Avatar } from "@resana/ui/avatar";
import { Badge } from "@resana/ui/badge";
import { Button } from "@resana/ui/button";
import { Dialog } from "@resana/ui/dialog";
import { Field, Input } from "@resana/ui/field";
import { Segmented } from "@resana/ui/segmented";
import { useToast } from "@resana/ui/toast";
import { Check, Trash2, UserPlus, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { type FormEvent, useState, useTransition } from "react";
import { CopyButton } from "@/components/copy-button";
import { Panel } from "@/components/settings/panel";
import { inviteMember, removeMember, updateMember } from "@/lib/actions/settings";
import type { Member } from "@/lib/api/types";

const POWERS = ["project", "publish", "message", "decide"] as const;
type Power = (typeof POWERS)[number];
type Role = "delegate" | "viewer";

function PowerPicker({
  value,
  onChange,
  disabled,
}: {
  value: Power[];
  onChange: (next: Power[]) => void;
  disabled?: boolean;
}) {
  const t = useTranslations("settings.members.powers");
  return (
    <div className="flex flex-wrap gap-1.5">
      {POWERS.map((power) => {
        const on = value.includes(power);
        return (
          <button
            key={power}
            type="button"
            disabled={disabled}
            aria-pressed={on}
            title={t(`${power}.body`)}
            onClick={() => onChange(on ? value.filter((p) => p !== power) : [...value, power])}
            className={`rounded-full border px-3 py-1 text-xs font-semibold transition ${
              on
                ? "border-violet bg-violet/12 text-violet-700 dark:text-violet"
                : "border-line text-muted hover:text-fg"
            }`}
          >
            {t(`${power}.title`)}
          </button>
        );
      })}
    </div>
  );
}

export function MembersManager({ members }: { members: Member[] }) {
  const t = useTranslations("settings.members");
  const roles = useTranslations("nav.roles");
  const toast = useToast();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState("");
  const [role, setRole] = useState<Role>("viewer");
  const [powers, setPowers] = useState<Power[]>(["project", "message"]);
  const [invite, setInvite] = useState<string | null>(null);
  const [pending, run] = useTransition();

  function submit(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      const result = await inviteMember(name.trim(), role, role === "viewer" ? [] : powers);
      if (result.ok) setInvite(result.data.url);
      else
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
    });
  }

  function change(id: string, next: Power[]) {
    run(async () => {
      const result = await updateMember(id, next);
      toast.show(result.ok ? t("updated") : (result.problem.detail ?? t("failed")), {
        tone: result.ok ? "success" : "danger",
      });
    });
  }

  function remove(id: string) {
    run(async () => {
      const result = await removeMember(id);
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
            setInvite(null);
            setName("");
            setOpen(true);
          }}
        >
          <UserPlus className="size-4" aria-hidden />
          {t("invite")}
        </Button>
      }
    >
      <ul className="flex flex-col divide-y divide-line">
        {members.map((member) => (
          <li key={member.id} className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center">
            <div className="flex min-w-0 flex-1 items-center gap-3">
              <Avatar name={member.display_name} size={40} />
              <div className="min-w-0">
                <p className="truncate font-semibold">{member.display_name}</p>
                <p className="flex items-center gap-2 text-xs text-muted">
                  {roles.has(member.role) ? roles(member.role) : member.role}
                  {member.status !== "active" ? (
                    <Badge tone="copper">
                      {t(`status.${member.status === "invited" ? "invited" : "other"}`)}
                    </Badge>
                  ) : null}
                </p>
              </div>
            </div>
            {member.role !== "owner" ? (
              <div className="flex items-center gap-2">
                {member.role === "delegate" ? (
                  <PowerPicker
                    value={member.powers as Power[]}
                    disabled={pending}
                    onChange={(next) => change(member.id, next)}
                  />
                ) : (
                  <span className="text-xs text-muted">{t("viewerSummary")}</span>
                )}
                <Button
                  variant="ghost"
                  size="icon"
                  aria-label={t("remove")}
                  disabled={pending}
                  onClick={() => remove(member.id)}
                >
                  <Trash2 className="size-4" aria-hidden />
                </Button>
              </div>
            ) : null}
          </li>
        ))}
      </ul>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title={t("inviteTitle")}
        description={invite ? t("inviteReady") : t("inviteBody")}
        footer={
          invite ? (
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
                form="invite-member"
                loading={pending}
                disabled={!name.trim()}
              >
                {t("create")}
              </Button>
            </>
          )
        }
      >
        {invite ? (
          <div className="flex items-center gap-2 rounded-control bg-fg/4 p-2">
            <code className="latin min-w-0 flex-1 truncate px-2 text-sm">{invite}</code>
            <CopyButton value={invite} />
          </div>
        ) : (
          <form id="invite-member" onSubmit={submit} className="flex flex-col gap-4">
            <Field label={t("name")}>
              {(props) => (
                <Input
                  {...props}
                  value={name}
                  onChange={(event) => setName(event.target.value)}
                  required
                />
              )}
            </Field>
            <div className="flex flex-col gap-2">
              <Segmented<Role>
                label={t("roleLabel")}
                value={role}
                onChange={setRole}
                options={[
                  { value: "viewer", label: t("roles.viewer"), tone: "sky" },
                  { value: "delegate", label: t("roles.delegate"), tone: "copper" },
                ]}
              />
              <p className="text-xs leading-6 text-muted">
                {role === "viewer" ? t("viewerNote") : t("delegateNote")}
              </p>
            </div>
            {role === "delegate" ? (
              <div className="flex flex-col gap-2">
                <span className="text-sm font-medium">{t("powersLabel")}</span>
                <PowerPicker value={powers} onChange={setPowers} />
                <p className="text-xs leading-6 text-muted">{t("decideNote")}</p>
              </div>
            ) : null}
          </form>
        )}
      </Dialog>
    </Panel>
  );
}
