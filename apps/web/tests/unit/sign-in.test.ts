import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GET as login } from "@/app/auth/login/route";
import { POST as logout } from "@/app/auth/logout/route";
import { env } from "@/lib/env";
import { IdentityError, refused } from "@/lib/identity";
import { checkProduction } from "@/lib/production";
import { safeReturnTo } from "@/lib/return-to";
import { SESSION_COOKIE, sealSession, sessionFromTokens } from "@/lib/session";

afterEach(() => vi.unstubAllGlobals());

const location = async () => {
  const response = await login(new NextRequest("http://niroo.test/auth/login?next=/hires"));
  return new URL(response.headers.get("location") ?? "");
};

describe("safeReturnTo", () => {
  it.each([
    "//evil.test",
    "/\\evil.test",
    "/\t/evil.test",
    "/\n/evil.test",
    "/\r/evil.test",
    "https://evil.test",
    null,
  ])("refuses %j", (bad) => {
    expect(safeReturnTo(bad)).toBe("/");
  });

  it("keeps a page of this site", () => {
    expect(safeReturnTo("/hires?x=1")).toBe("/hires?x=1");
  });
});

it("shows a readable page while Core is down, and signs in when it is back", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(() => Promise.reject(new TypeError("fetch failed"))),
  );
  const page = await location();
  expect(page.pathname).toBe("/login");
  expect(page.searchParams.get("error")).toBe("signin");
  expect(page.searchParams.get("next")).toBe("/hires");
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => Response.json({})),
  );
  expect((await location()).pathname).toBe("/identity/oauth/authorize");
});

describe("signing out", () => {
  const leave = async () => {
    const session = sessionFromTokens({
      access_token: "h.e30.s",
      refresh_token: "r1",
      expires_in: 900,
    });
    const cookie = `${SESSION_COOKIE}=${await sealSession(session, env.sessionSecret)}`;
    return logout(
      new NextRequest("http://niroo.test/auth/logout", { method: "POST", headers: { cookie } }),
    );
  };

  it("ends the refresh token with the client's secret, the cookie and Core's own session", async () => {
    const core = vi.fn(async (_url: string, _init?: RequestInit) =>
      Response.json({ end_session_endpoint: "http://core.test/oauth/logout" }),
    );
    vi.stubGlobal("fetch", core);
    const response = await leave();
    const [url, init] = core.mock.calls[0] ?? [];
    expect(url).toMatch(/\/oauth\/revoke$/);
    expect(String(init?.body)).toBe("token=r1&token_type_hint=refresh_token");
    expect(new Headers(init?.headers).get("authorization")).toMatch(/^Basic /);
    expect(response.headers.getSetCookie().join()).toMatch(
      new RegExp(`${SESSION_COOKIE}=; Path=/;`),
    );
    const page = new URL(response.headers.get("location") ?? "");
    expect(page.pathname).toMatch(/\/oauth\/logout$/);
    expect(page.searchParams.get("post_logout_redirect_uri")).toBe(env.publicUrl);
  });

  it("works while Core is down", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.reject(new TypeError("fetch failed"))),
    );
    const response = await leave();
    expect(response.status).toBe(303);
    expect(response.headers.getSetCookie().join()).toContain(`${SESSION_COOKIE}=;`);
  });
});

it("signs out only when Core refuses the token", () => {
  expect(refused(new IdentityError(400, "invalid_grant"))).toBe(true);
  expect(refused(new IdentityError(503, "invalid_response"))).toBe(false);
  expect(refused(new IdentityError(429, "slow_down"))).toBe(false);
  expect(refused(new TypeError("fetch failed"))).toBe(false);
});

it("does not run in production with a development secret", () => {
  const own = "k9".repeat(20);
  const live = { NODE_ENV: "production", NIROO_WEB_PUBLIC_URL: "https://niroo.example" };
  expect(() => checkProduction(live)).toThrow("NIROO_WEB_SESSION_SECRET");
  expect(() => checkProduction({ ...live, NIROO_WEB_SESSION_SECRET: own })).toThrow(
    "NIROO_WEB_CLIENT_SECRET",
  );
  expect(() =>
    checkProduction({ ...live, NIROO_WEB_SESSION_SECRET: own, NIROO_WEB_CLIENT_SECRET: own }),
  ).not.toThrow();
});
