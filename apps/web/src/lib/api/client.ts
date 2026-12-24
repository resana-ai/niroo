import "server-only";
import { headers as requestHeaders } from "next/headers";
import { redirect } from "next/navigation";
import createClient, { type Client } from "openapi-fetch";
import { getLocale } from "next-intl/server";
import { getSession } from "../auth";
import { env } from "../env";
import type { paths } from "./schema";

export type Api = Client<paths>;

export async function api(options: { business?: string | null } = {}): Promise<Api> {
  const session = await getSession();
  const locale = await getLocale();
  const headers: Record<string, string> = { "Accept-Language": locale };
  if (session) headers.Authorization = `Bearer ${session.accessToken}`;
  const business = options.business === undefined ? session?.business : options.business;
  if (business) headers["X-Resana-Org"] = business;
  return createClient<paths>({
    baseUrl: env.apiUrl,
    headers,
    cache: "no-store",
    // The middleware hook would generate a random request ID during Next prerender.
    async fetch(request, init?: RequestInit) {
      const response = await globalThis.fetch(request, init);
      if (response.status === 401) {
        const target = (await requestHeaders()).get("x-resana-return-to");
        if (target)
          redirect("/auth/login?" + new URLSearchParams({ next: target, locale }).toString());
      }
      return response;
    },
  });
}

export async function publicApi(): Promise<Api> {
  const locale = await getLocale();
  return createClient<paths>({
    baseUrl: env.apiUrl,
    headers: { "Accept-Language": locale },
    cache: "no-store",
  });
}
