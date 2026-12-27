// @vitest-environment node
import "next/dist/server/node-environment-baseline";
import { adapter } from "next/dist/server/web/adapter";
import { getRelativeURL } from "next/dist/shared/lib/router/utils/relativize-url";
import { afterEach, expect, it, vi } from "vitest";
import config from "../../next.config";
import { env } from "@/lib/env";
import { SESSION_COOKIE, sealSession, sessionFromTokens } from "@/lib/session";
import proxy from "@/proxy";

afterEach(() => {
  vi.unstubAllEnvs();
});

it.each(["127.0.0.1", "[::1]", "localhost", "0.0.0.0"])(
  "keeps protected routes internal on %s",
  async (host) => {
    vi.stubEnv(
      "__NEXT_NO_MIDDLEWARE_URL_NORMALIZE",
      config.skipProxyUrlNormalize ? "1" : undefined,
    );
    const session = sessionFromTokens({
      access_token: "h.e30.s",
      refresh_token: "r",
      expires_in: 900,
    });
    const cookie = SESSION_COOKIE + "=" + (await sealSession(session, env.sessionSecret));

    async function route(path: string) {
      const url = `http://${host}:3000${path}`;
      const { response, waitUntil } = await adapter({
        page: "/proxy",
        handler: async (request) => proxy(request),
        request: {
          method: "GET",
          url,
          headers: {
            host: "product.example.test",
            cookie,
            "accept-language": "en",
            ...(path.includes("_rsc=") && { rsc: "1" }),
          },
          signal: new AbortController().signal,
        },
      });
      await waitUntil;
      const target =
        response.headers.get("x-middleware-rewrite") ?? response.headers.get("location");
      return target ? getRelativeURL(target, url) : null;
    }

    expect(await route("/hires/h_1?q=abc")).toBe("/en/hires/h_1?q=abc");
    expect(await route("/hires/h_1?_rsc=demo")).toBe("/en/hires/h_1?_rsc=demo");
    expect(await route("/en/hires/h_1?q=abc")).toBe("/hires/h_1?q=abc");
    expect(await route("/fa/hires/h_1")).toBeNull();
    expect(await route("/?q=abc")).toBe("/en/home?q=abc");
    expect(await route("/fa?q=abc")).toBe("/fa/home?q=abc");
  },
);
