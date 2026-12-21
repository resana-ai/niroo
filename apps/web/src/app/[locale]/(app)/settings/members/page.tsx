import { setRequestLocale } from "next-intl/server";
import { MembersManager } from "@/components/settings/members-manager";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { ownerOnly } from "@/lib/membership";

export default async function MemberSettings({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  await ownerOnly(locale);
  const members = unwrap(await (await api()).GET("/v1/business/members"));
  return <MembersManager members={members} />;
}
