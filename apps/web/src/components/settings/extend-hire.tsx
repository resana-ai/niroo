"use client";

import { useLocale, useTranslations } from "next-intl";
import { CheckoutButton } from "@/components/settings/checkout-button";
import { checkoutPrice, formatShortDate, type Locale } from "@/lib/format";

type Props = { hireId: string; expiresAt: string; price: number };

export function ExtendHire({ hireId, expiresAt, price }: Props) {
  const lang = useLocale() as Locale;
  const t = useTranslations("settings.billing");
  return (
    <div className="rounded-card border border-line bg-surface p-5">
      <p className="mb-3 text-sm leading-7 text-muted">
        {t("extension", {
          when: formatShortDate(expiresAt, lang),
          price: checkoutPrice(price, lang),
        })}
      </p>
      <CheckoutButton product="extension" hireId={hireId} />
    </div>
  );
}
