// @vitest-environment node
import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { SESSION_COOKIE, sealSession } from "@/lib/session";

const SECRET = "a-test-secret-that-is-long-enough-32b";
const session = await sealSession(
  {
    accessToken: "token-1",
    refreshToken: "refresh-1",
    expiresAt: 4102444800,
    sub: "usr_1",
    name: "سارا",
    phone: "",
    business: "org_1",
  },
  SECRET,
);

const SITE = "http://web.test";
let signedIn = true;

async function call(
  method: "GET" | "POST",
  path: string,
  body?: string,
  headers: Record<string, string> = {},
) {
  const { GET, POST } = await import("@/app/bff/copilot/[...path]/route");
  const request = new NextRequest(`${SITE}/bff/copilot/${path}`, {
    method,
    headers: {
      ...(signedIn ? { cookie: `${SESSION_COOKIE}=${session}` } : {}),
      ...(method === "POST" ? { origin: SITE, "content-type": "application/json" } : {}),
      ...headers,
    },
    ...(body === undefined ? {} : { body }),
  });
  return (method === "GET" ? GET : POST)(request, {
    params: Promise.resolve({ path: path.split("/") }),
  });
}

describe("the Copilot route", () => {
  let fetcher: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    signedIn = true;
    vi.resetModules();
    vi.stubEnv("NIROO_WEB_PUBLIC_URL", SITE);
    vi.stubEnv("NIROO_WEB_SESSION_SECRET", SECRET);
    vi.stubEnv("NIROO_WEB_IDENTITY_INTERNAL_URL", "http://core.internal");
    vi.stubEnv("NIROO_WEB_HIRE_CORE_URL", "http://core.test");
    fetcher = vi
      .fn()
      .mockImplementation(
        async () => new Response("{}", { headers: { "Content-Type": "application/json" } }),
      );
    vi.stubGlobal("fetch", fetcher);
  });

  afterEach(() => {
    vi.unstubAllEnvs();
    vi.unstubAllGlobals();
  });

  it("reaches the six Core routes as the signed-in person, in their organisation", async () => {
    await call("POST", "runs", '{"goal":"x"}');
    await call("GET", "runs/cop_1");
    await call("POST", "runs/cop_1/decisions", "{}");
    await call("POST", "assist", "{}");
    await call("POST", "classify", "{}");
    await call("POST", "refine", "{}");
    expect(fetcher.mock.calls.map(([url]) => url)).toEqual([
      "http://core.internal/platform/v1/copilot/runs",
      "http://core.internal/platform/v1/copilot/runs/cop_1",
      "http://core.internal/platform/v1/copilot/runs/cop_1/decisions",
      "http://core.internal/platform/v1/ai/assist",
      "http://core.internal/platform/v1/ai/classify",
      "http://core.internal/platform/v1/ai/refine",
    ]);
    const init = fetcher.mock.calls[0]?.[1] as RequestInit;
    expect(init.headers).toMatchObject({
      Authorization: "Bearer token-1",
      "X-Resana-Org": "org_1",
    });
    expect(init.body).toBe('{"goal":"x"}');
  });

  it("lets nothing else through", async () => {
    expect((await call("GET", "runs")).status).toBe(404);
    expect((await call("POST", "settings", "{}")).status).toBe(404);
    expect((await call("POST", "runs/..%2F..%2Fsettings/decisions", "{}")).status).toBe(404);
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("refuses another site, a body that is not JSON, one that is too large, and a visitor", async () => {
    const evil = { origin: "https://evil.example.net" };
    expect((await call("POST", "refine", "{}", evil)).status).toBe(403);
    const text = { "content-type": "text/plain" };
    expect((await call("POST", "refine", "x", text)).status).toBe(415);
    expect((await call("POST", "refine", "x".repeat(41_000))).status).toBe(413);
    signedIn = false;
    expect((await call("POST", "refine", "{}")).status).toBe(401);
    expect(fetcher).not.toHaveBeenCalled();
  });

  it("is not there without a shared Core, and says when Core does not answer", async () => {
    fetcher.mockRejectedValue(new Error("down"));
    expect((await call("POST", "refine", "{}")).status).toBe(504);
    vi.stubEnv("NIROO_WEB_HIRE_CORE_URL", "");
    vi.resetModules();
    expect((await call("POST", "refine", "{}")).status).toBe(404);
  });
});
