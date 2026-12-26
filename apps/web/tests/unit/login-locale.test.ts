// @vitest-environment node
import { NextRequest } from "next/server";
import { afterEach, expect, it, vi } from "vitest";
import { GET as callback } from "@/app/auth/callback/route";
import { GET as login } from "@/app/auth/login/route";
import { env } from "@/lib/env";
import { MINI_LINK } from "@/lib/mini";
import { loginTarget } from "@/lib/return-to";
import { FLOW_COOKIE, readFlow } from "@/lib/session";

vi.mock("server-only", () => ({}));
afterEach(() => vi.unstubAllGlobals());

const route = "/hires/qa-private?stage=applied&stage=review&view=a%2Bb#activity";

it.each([
  ["/fa" + route, "en", "fa", "/fa" + route],
  ["/en" + route, "fa", "en", "/en" + route],
  [route, "fa", "fa", "/fa" + route],
  [route, "en", "en", route],
])(
  "honors the destination language on %s with preference %s",
  async (next, cookie, locale, page) => {
    const identity = vi.fn(async (url: string | URL) => {
      if (String(url).endsWith("/oauth/token")) {
        return Response.json({
          access_token: "qa.e30.local",
          refresh_token: "refresh",
          expires_in: 900,
        });
      }
      return Response.json({ businesses: [{ id: "qa-org" }] });
    });
    vi.stubGlobal("fetch", identity);
    const entry = new URL("/auth/login", env.publicUrl);
    entry.searchParams.set("next", next);
    const response = await login(
      new NextRequest(entry, { headers: { cookie: `niroo_locale=${cookie}` } }),
    );
    const authorize = new URL(response.headers.get("location") ?? "");
    expect(authorize.searchParams.get("ui_locales")).toBe(locale);
    expect(authorize.searchParams.get("redirect_uri")).toBe(env.publicUrl + "/auth/callback");
    expect(authorize.searchParams.has("next")).toBe(false);
    expect(authorize.href).not.toContain("qa-private");
    expect(response.headers.get("referrer-policy")).toBe("no-referrer");
    expect(response.headers.get("cache-control")).toContain("no-store");
    const pending = response.cookies.get(FLOW_COOKIE);
    expect(pending?.httpOnly).toBe(true);
    expect(await readFlow(pending?.value, env.sessionSecret)).toMatchObject({ next: page, locale });
    const back = new URL("/auth/callback", env.publicUrl);
    back.searchParams.set("state", authorize.searchParams.get("state") ?? "");
    back.searchParams.set("code", "test");
    const done = await callback(
      new NextRequest(back, {
        headers: { cookie: `${FLOW_COOKIE}=${pending?.value}` },
      }),
    );
    expect(done.headers.get("location")).toBe(env.publicUrl + page);
  },
);

it("shows the Persian retry route with the original filters on an issuer outage", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(null, { status: 503 })),
  );
  const entry = new URL("/auth/login", env.publicUrl);
  entry.searchParams.set("next", "/fa" + route);
  const response = await login(new NextRequest(entry));
  const retry = new URL(response.headers.get("location") ?? "");
  expect(retry.pathname).toBe("/fa/login");
  expect(retry.searchParams.get("next")).toBe("/fa" + route);
  expect(retry.searchParams.get("error")).toBe("signin");
});

it("keeps the sealed Persian destination on a cancelled callback and avoids an automatic retry", async () => {
  const metadata = vi.fn(async () => Response.json({}));
  vi.stubGlobal("fetch", metadata);
  const page = "/fa" + route;
  const entry = new URL("/auth/login", env.publicUrl);
  entry.searchParams.set("next", page);
  const response = await login(new NextRequest(entry));
  const cookie = FLOW_COOKIE + "=" + response.cookies.get(FLOW_COOKIE)?.value;
  const back = new URL("/auth/callback?error=access_denied", env.publicUrl);
  const cancelled = await callback(new NextRequest(back, { headers: { cookie } }));
  const retry = new URL(cancelled.headers.get("location") ?? "");
  expect(retry.pathname).toBe("/fa/login");
  expect(retry.searchParams.get("error")).toBe("signin");
  expect(retry.searchParams.get("next")).toBe(page);
  expect(metadata).toHaveBeenCalledTimes(1);
});

it("changes language only on product pages and avoids sign-in loops", () => {
  expect(loginTarget("/fa" + route, "en", "fa")).toEqual({ next: route, locale: "en" });
  expect(loginTarget(route, "fa", "en")).toEqual({ next: "/fa" + route, locale: "fa" });
  expect(loginTarget(MINI_LINK, "fa").next).toBe(MINI_LINK);
  expect(loginTarget("/fa/login?error=signin", null).next).toBe("/fa");
  expect(loginTarget("//own.invalid/fa", null).next).toBe("/");
});
