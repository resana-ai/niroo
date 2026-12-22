import { setRequestLocale } from "next-intl/server";
import { NotificationsForm } from "@/components/settings/notifications-form";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";

export default async function NotificationSettings({
  params,
}: {
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const notifications = unwrap(await (await api()).GET("/v1/settings/notifications"));
  return <NotificationsForm initial={notifications} />;
}
