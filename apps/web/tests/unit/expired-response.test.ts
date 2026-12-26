// @vitest-environment node
import { afterEach, expect, it, vi } from "vitest";
import { api } from "../../src/lib/api/client";

vi.mock("../../src/lib/auth", () => ({ getSession: async () => ({ accessToken: "unusable" }) }));

const from = "x-resana-return-to";
const destination = "/fa/hires?view=list&filter=1";
const hints = new Headers();
vi.mock("server-only", () => ({}));
vi.mock("next-intl/server", () => ({ getLocale: async () => "fa" }));
vi.mock("next/navigation", () => ({
  redirect: (url: string) => {
    throw new Error(url);
  },
}));
vi.mock("next/headers", () => ({
  cookies: async () => ({ get: () => ({ value: "unusable" }) }),
  headers: async () => hints,
}));
vi.mock("../../src/lib/env", () => ({
  env: { apiUrl: "http://private.test" },
}));

afterEach(() => {
  hints.delete(from);
  vi.unstubAllGlobals();
});

async function read() {
  const client = await api();
  // The request is handled by the test transport and never leaves the process.
  return (await client.GET("/v1/hires")).response.status;
}

it("recovers a private link only for a rejected session", async () => {
  vi.stubGlobal("fetch", async () => new Response(null, { status: 401 }));
  expect(await read()).toBe(401);
  hints.set(from, destination);
  const target =
    "/auth/login?" + new URLSearchParams({ next: destination, locale: "fa" }).toString();
  await expect(read()).rejects.toThrow(target);
  vi.stubGlobal("fetch", async () => new Response(null, { status: 403 }));
  expect(await read()).toBe(403);
});
