import { redirect } from "@/i18n/navigation";
import { currentRole } from "@/lib/membership";

export default async function SettingsIndex({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  const owner = (await currentRole()) === "owner";
  redirect({ href: owner ? "/settings/business" : "/settings/notifications", locale });
}
