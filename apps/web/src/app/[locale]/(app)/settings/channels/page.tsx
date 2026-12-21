import { setRequestLocale } from "next-intl/server";
import { ChannelsManager } from "@/components/settings/channels-manager";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { ownerOnly } from "@/lib/membership";

export default async function ChannelSettings({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  await ownerOnly(locale);
  const client = await api();
  const [channels, bots] = await Promise.all([
    client.GET("/v1/channels").then(unwrap),
    client.GET("/v1/channels/bots").then(unwrap),
  ]);
  return <ChannelsManager channels={channels} bots={bots} />;
}
