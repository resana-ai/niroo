import { getTranslations, setRequestLocale } from "next-intl/server";
import type { ReactNode } from "react";
import { PageHeader } from "@/components/page-header";
import { SettingsNav } from "@/components/settings/nav";
import { env } from "@/lib/env";
import { currentRole } from "@/lib/membership";

export default async function SettingsLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("settings");
  const owner = (await currentRole()) === "owner";
  return (
    <>
      <PageHeader title={t("title")} description={t("description")} />
      <div className="grid gap-8 lg:grid-cols-[14rem_1fr]">
        <SettingsNav owner={owner} companion={env.companion} />
        <div className="min-w-0">{children}</div>
      </div>
    </>
  );
}
