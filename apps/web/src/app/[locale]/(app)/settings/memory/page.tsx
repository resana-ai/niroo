import { setRequestLocale } from "next-intl/server";
import { MemoryList } from "@/components/settings/memory-list";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { ownerOnly } from "@/lib/membership";

export default async function MemorySettings({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  await ownerOnly(locale);
  const items = unwrap(await (await api()).GET("/v1/memory"));
  return <MemoryList items={items} />;
}
