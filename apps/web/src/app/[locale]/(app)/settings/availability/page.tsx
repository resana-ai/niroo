import { setRequestLocale } from "next-intl/server";
import { AvailabilityForm } from "@/components/settings/availability-form";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { ownerOnly } from "@/lib/membership";

export default async function AvailabilitySettings({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  await ownerOnly(locale);
  const availability = unwrap(await (await api()).GET("/v1/settings/availability"));
  return <AvailabilityForm initial={availability} />;
}
