"use client";

import { Switch } from "@resana/ui/switch";
import { useToast } from "@resana/ui/toast";
import { useTranslations } from "next-intl";
import { useState, useTransition } from "react";
import { CheckoutButton } from "@/components/settings/checkout-button";
import { setAlwaysOn } from "@/lib/actions/owner";

export function AlwaysOn({
  hireId,
  on,
  version,
  plus,
}: {
  hireId: string;
  on: boolean;
  version: number;
  plus: boolean;
}) {
  const t = useTranslations("hire.alwaysOn");
  const toast = useToast();
  const [checked, setChecked] = useState(on);
  const [pending, run] = useTransition();

  function toggle(value: boolean) {
    setChecked(value);
    run(async () => {
      const result = await setAlwaysOn(hireId, value, version);
      if (!result.ok) {
        setChecked(!value);
        toast.show(result.problem.detail ?? t("failed"), { tone: "danger" });
        return;
      }
      toast.show(value ? t("turnedOn") : t("turnedOff"), { tone: "success" });
    });
  }

  return (
    <div className="rounded-card border border-line bg-surface p-5">
      <Switch
        id="always-on"
        checked={checked}
        disabled={pending || !plus}
        onChange={toggle}
        label={t("label")}
        description={t("hint")}
      />
      {plus ? null : (
        <div className="mt-4 flex flex-wrap items-center gap-3">
          <p className="text-sm text-muted">{t("plus")}</p>
          <CheckoutButton product="plus" />
        </div>
      )}
    </div>
  );
}
