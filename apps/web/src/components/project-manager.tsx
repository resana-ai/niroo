"use client";

import { UserRoundCheck } from "lucide-react";
import { useState, useTransition } from "react";
import { assignManager } from "@/lib/actions/owner";

type Manager = { id: string; name: string };

export function ProjectManager({
  id,
  version,
  current,
  choices,
  fa,
}: {
  id: string;
  version: number;
  current: Manager | null;
  choices: Manager[];
  fa: boolean;
}) {
  const [selected, choose] = useState(current?.id ?? "");
  const [error, setError] = useState(false);
  const [pending, start] = useTransition();
  const t = (en: string, ir: string) => (fa ? ir : en);
  const unchanged = selected === (current?.id ?? "");
  return (
    <section
      className="grid gap-3 rounded-card border border-line bg-surface p-4 text-sm"
      dir={fa ? "rtl" : "ltr"}
    >
      <label className="grid min-w-0 gap-2">
        <span className="inline-flex items-center gap-2 font-semibold">
          <UserRoundCheck size={16} aria-hidden />
          {t("Project manager", "مدیر پروژه")}
        </span>
        <select
          className="min-w-0 w-full rounded-control border border-line bg-surface p-2 text-fg"
          disabled={pending}
          value={selected}
          onChange={(event) => {
            choose(event.target.value);
            setError(false);
          }}
        >
          <option value="">{t("Unassigned", "بدون مدیر")}</option>
          {choices.map((member) => (
            <option key={member.id} value={member.id}>
              {member.name} · {member.id.slice(-6)}
            </option>
          ))}
        </select>
      </label>
      <p className="text-muted">
        {t(
          "Choose the owner or a delegate with project access. Assigning a manager leaves permissions unchanged.",
          "مالک یا نماینده‌ای با دسترسی به پروژه‌ها را انتخاب کنید. تعیین مدیر، دسترسی‌ها را تغییر نمی‌دهد.",
        )}
      </p>
      {error ? (
        <p role="alert">
          {t(
            "Assignment could not be saved. Refresh and check that the person still has access.",
            "تغییر مدیر ذخیره نشد. صفحه را تازه کنید و دسترسی این فرد را بررسی کنید.",
          )}
        </p>
      ) : null}
      <button
        type="button"
        disabled={pending || unchanged}
        className="justify-self-start rounded-control bg-fg px-3 py-2 font-semibold text-bg disabled:opacity-50"
        onClick={() =>
          start(async () => {
            setError(false);
            try {
              const result = await assignManager(id, version, selected || null);
              if (!result.ok) setError(true);
            } catch {
              setError(true);
            }
          })
        }
      >
        {pending ? t("Saving…", "در حال ذخیره…") : t("Save assignment", "ذخیره مدیر پروژه")}
      </button>
    </section>
  );
}
