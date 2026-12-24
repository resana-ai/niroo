"use server";

import { cookies } from "next/headers";
import { revalidatePath } from "next/cache";
import { api } from "../api/client";
import { unwrap } from "../api/errors";
import { getSession } from "../auth";
import { env } from "../env";
import { SESSION_COOKIE, SESSION_TTL, sealSession } from "../session";
import { attempt, type Result } from "./result";

async function rememberBusiness(business: string): Promise<void> {
  const session = await getSession();
  if (!session) return;
  (await cookies()).set(
    SESSION_COOKIE,
    await sealSession({ ...session, business }, env.sessionSecret),
    {
      httpOnly: true,
      sameSite: "lax",
      secure: env.secureCookies,
      path: "/",
      maxAge: SESSION_TTL,
    },
  );
}

export async function switchBusiness(business: string): Promise<Result> {
  return attempt(async () => {
    const me = unwrap(await (await api({ business: null })).GET("/v1/me"));
    if (!me.businesses.some((b) => b.business_id === business)) throw new Error("not a member");
    await rememberBusiness(business);
    revalidatePath("/", "layout");
    return undefined;
  });
}

export async function acceptInvite(token: string): Promise<Result> {
  return attempt(async () => {
    const member = unwrap(
      await (
        await api({ business: null })
      ).POST("/v1/business/members/accept", { body: { token } }),
    );
    await rememberBusiness(member.business_id);
    revalidatePath("/", "layout");
    return undefined;
  });
}

export interface BusinessForm {
  name: string;
  city: string;
  industry: "cafe_restaurant" | "retail" | "office" | "workshop" | "clinic" | "startup" | "other";
  size: "1-5" | "6-10" | "11-20" | "21-50";
  area?: string;
  tone: "friendly" | "formal";
}

export async function createBusiness(form: BusinessForm): Promise<Result<{ id: string }>> {
  return attempt(async () => {
    const created = unwrap(
      await (
        await api({ business: null })
      ).POST("/v1/business", {
        body: { ...form, area: form.area || null },
      }),
    );
    await rememberBusiness(created.id);
    revalidatePath("/", "layout");
    return { id: created.id };
  });
}

export async function linkTokens(): Promise<
  Result<{ bale: string; telegram: string; expiresAt: string }>
> {
  return attempt(async () => {
    const out = unwrap(await (await api()).POST("/v1/me/link-tokens"));
    return { bale: out.bale_url, telegram: out.telegram_url, expiresAt: out.expires_at };
  });
}
