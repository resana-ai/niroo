import { setRequestLocale } from "next-intl/server";
import { PoolManager } from "@/components/settings/pool-manager";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { ownerOnly } from "@/lib/membership";

export default async function PoolSettings({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  await ownerOnly(locale);
  const client = await api();
  const [business, members] = await Promise.all([
    client.GET("/v1/business").then(unwrap),
    client.GET("/v1/pool").then(unwrap),
  ]);
  return <PoolManager business={business} members={members} />;
}
