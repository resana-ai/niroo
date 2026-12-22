import { setRequestLocale } from "next-intl/server";
import { WebhooksManager } from "@/components/settings/webhooks-manager";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { ownerOnly } from "@/lib/membership";

export default async function WebhookSettings({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  await ownerOnly(locale);
  const client = await api();
  const [webhooks, plan] = await Promise.all([
    client.GET("/v1/webhooks").then(unwrap),
    client.GET("/v1/billing/plan").then(unwrap),
  ]);
  return <WebhooksManager webhooks={webhooks} plus={plan.plan === "plus"} />;
}
