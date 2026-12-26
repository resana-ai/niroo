// @vitest-environment node
import { readdirSync } from "node:fs";
import { NextRequest } from "next/server";
import { expect, it } from "vitest";
import proxy from "@/proxy";
import { env } from "@/lib/env";
import { SESSION_COOKIE, sealSession, sessionFromTokens } from "@/lib/session";

const from = "x-resana-return-to";
const path = "/fa/hires/project?stage=offer&status=1&status=2";
const origin = "http://localhost:3000";

it("keeps an encoded private destination on the localized login shortcut", async () => {
  const next = path + "#filters";
  const entry = new URL("/fa/login", origin);
  entry.searchParams.set("next", next);
  const response = await proxy(new NextRequest(entry));
  const login = new URL(response.headers.get("location") ?? "");
  expect(login.pathname).toBe("/auth/login");
  expect(login.searchParams.get("locale")).toBe("fa");
  expect(login.searchParams.get("next")).toBe(next);
});

it("keeps the view when redirecting the localized dashboard alias", async () => {
  const response = await proxy(new NextRequest(origin + "/fa/home?view=calendar&_rsc=omit"));
  const target = new URL(response.headers.get("location") ?? "");
  expect(target.pathname + target.search).toBe("/fa?view=calendar");
});

it("replaces a spoofed hint with the private page for server-side 401 recovery", async () => {
  const session = sessionFromTokens({
    access_token: "h.e30.s",
    refresh_token: "r",
    expires_in: 900,
  });
  const cookie = SESSION_COOKIE + "=" + (await sealSession(session, env.sessionSecret));
  const request = new NextRequest(origin + path + "&_rsc=transport", {
    headers: { cookie, [from]: "/account", "accept-language": "fa" },
  });
  const response = await proxy(request);
  expect(response.headers.get("x-middleware-request-" + from)).toBe(path);
  expect(response.headers.get(from)).toBeNull();
});

it("strips the client hint on public pages", async () => {
  const request = new NextRequest(origin + "/", { headers: { [from]: "/account" } });
  expect((await proxy(request)).headers.get("x-middleware-request-" + from)).toBeNull();
});

it("returns by GET without replaying an expired submission or the flight query", async () => {
  const response = await proxy(
    new NextRequest(origin + path + "&_rsc=transport", { method: "POST" }),
  );
  expect(response.status).toBe(303);
  const login = new URL(response.headers.get("location")!);
  expect(login.pathname).toBe("/auth/login");
  expect(login.searchParams.get("next")).toBe(path);
});

it("gates all signed-in sections with or without a locale prefix", async () => {
  const pages: string[] = ["start", "invite"];
  for (const folder of ["(app)"]) {
    for (const entry of readdirSync("src/app/[locale]/" + folder, { withFileTypes: true })) {
      if (!entry.isDirectory() || /^[[_]/.test(entry.name) || ["home"].includes(entry.name))
        continue;
      pages.push(entry.name);
    }
  }
  expect(pages.length).toBeGreaterThan(2);
  for (const page of pages) {
    for (const prefix of ["/en", "/fa", ""]) {
      const address = prefix + "/" + page + "?source=assistant";
      const response = await proxy(new NextRequest(origin + address));
      expect(response.status, address).toBe(307);
      const login = new URL(response.headers.get("location")!);
      expect(login.pathname, address).toBe("/auth/login");
      expect(login.searchParams.get("next"), address).toBe(address);
    }
  }
});
