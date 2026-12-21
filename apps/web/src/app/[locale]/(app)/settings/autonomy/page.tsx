import { setRequestLocale } from "next-intl/server";
import { AutonomyForm } from "@/components/settings/autonomy-form";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { ownerOnly } from "@/lib/membership";

export default async function AutonomySettings({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  await ownerOnly(locale);
  const autonomy = unwrap(await (await api()).GET("/v1/settings/autonomy"));
  return <AutonomyForm initial={autonomy} />;
}
