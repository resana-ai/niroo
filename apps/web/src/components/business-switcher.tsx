"use client";

import { Building2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useTransition } from "react";
import { switchBusiness } from "@/lib/actions/session";
import type { ShellBusiness } from "./app-shell";

export function BusinessSwitcher({
  businesses,
  current,
}: {
  businesses: ShellBusiness[];
  current: string | undefined;
}) {
  const t = useTranslations("nav");
  const [pending, start] = useTransition();
  const active = businesses.find((b) => b.business_id === current) ?? businesses[0];
  if (!active) return null;
  if (businesses.length === 1) {
    return (
      <div className="flex items-center gap-3 border-y border-line px-3 py-3">
        <span className="grid size-5 place-items-center text-muted">
          <Building2 className="size-5" aria-hidden />
        </span>
        <div className="min-w-0">
          <p className="truncate text-sm font-bold">{active.name}</p>
          <p className="text-xs text-muted">{t(`roles.${active.role}`)}</p>
        </div>
      </div>
    );
  }
  return (
    <label className="flex flex-col gap-1.5">
      <span className="px-1 text-xs font-medium text-muted">{t("business")}</span>
      <select
        className="h-11 rounded-control border border-line bg-surface px-3 text-sm font-semibold"
        value={active.business_id}
        disabled={pending}
        onChange={(event) => {
          const value = event.target.value;
          start(async () => {
            await switchBusiness(value);
          });
        }}
      >
        {businesses.map((b) => (
          <option key={b.business_id} value={b.business_id}>
            {b.name}
          </option>
        ))}
      </select>
    </label>
  );
}
