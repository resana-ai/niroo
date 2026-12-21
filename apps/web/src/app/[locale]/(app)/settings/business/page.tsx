import { setRequestLocale } from "next-intl/server";
import { BusinessForm } from "@/components/settings/business-form";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { ownerOnly } from "@/lib/membership";

export default async function BusinessSettings({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  await ownerOnly(locale);
  const business = unwrap(await (await api()).GET("/v1/business"));
  return <BusinessForm business={business} />;
}
