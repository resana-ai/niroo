import "server-only";
import { cache } from "react";
import { redirect } from "@/i18n/navigation";
import { api } from "./api/client";
import { unwrap } from "./api/errors";
import { getSession } from "./auth";

export const me = cache(async () => unwrap(await (await api({ business: null })).GET("/v1/me")));

export const currentRole = cache(async (): Promise<string | null> => {
  const session = await getSession();
  if (!session) return null;
  const { businesses } = await me();
  const current = businesses.find((b) => b.business_id === session.business) ?? businesses[0];
  return current?.role ?? null;
});

export const canPlan = cache(async () => {
  const session = await getSession();
  if (!session) return false;
  const { businesses } = await me();
  const member = businesses.find((b) => b.business_id === session.business) ?? businesses[0];
  return member?.role === "owner" || Boolean(member?.powers.includes("project"));
});

export const staffingPending = cache(async () => {
  const session = await getSession();
  if (!session) return 0;
  const { businesses } = await me();
  const member = businesses.find((b) => b.business_id === session.business) ?? businesses[0];
  return member?.role === "owner" ? (member.pending_budgets ?? 0) : 0;
});

export async function ownerOnly(locale: string): Promise<void> {
  if ((await currentRole()) !== "owner") {
    redirect({ href: "/settings/notifications", locale });
  }
}
