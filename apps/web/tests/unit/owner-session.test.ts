import { afterEach, expect, it, vi } from "vitest";
import { ownerSession } from "@/lib/owner-session";

const tokens = {
  access_token: "e30.eyJzdWIiOiJ1c3IifQ.dGVzdA",
  refresh_token: "test",
  expires_in: 900,
};

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("recovers the existing business after a brief API interruption", async () => {
  vi.useFakeTimers();
  const request = vi
    .fn()
    .mockRejectedValueOnce(new TypeError("offline"))
    .mockResolvedValueOnce(new Response(null, { status: 503 }))
    .mockResolvedValueOnce(Response.json({ businesses: [{ business_id: "biz_1" }] }));
  vi.stubGlobal("fetch", request);
  const result = ownerSession(tokens);
  await vi.runAllTimersAsync();
  expect((await result).session.business).toBe("biz_1");
  expect(request).toHaveBeenCalledTimes(3);
});

it("never retries denied access", async () => {
  const request = vi.fn().mockResolvedValue(new Response(null, { status: 403 }));
  vi.stubGlobal("fetch", request);
  expect((await ownerSession(tokens)).business).toBe(false);
  expect(request).toHaveBeenCalledTimes(1);
});
