import { setRequestLocale } from "next-intl/server";
import { TemplatesForm } from "@/components/settings/templates-form";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { ownerOnly } from "@/lib/membership";

export default async function TemplateSettings({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  await ownerOnly(locale);
  const templates = unwrap(await (await api()).GET("/v1/settings/templates"));
  return <TemplatesForm initial={templates} />;
}
