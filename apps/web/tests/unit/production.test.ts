import { describe, expect, it } from "vitest";
import { checkProduction } from "@/lib/production";

describe("a production server", () => {
  const live = {
    ENVIRONMENT: "production",
    NIROO_WEB_PUBLIC_URL: "https://product.example",
    NIROO_WEB_SESSION_SECRET: "k9".repeat(20),
    NIROO_WEB_CLIENT_SECRET: "k9".repeat(20),
  };

  it("starts with its own secrets and a public address", () => {
    expect(() => checkProduction(live)).not.toThrow();
  });

  it.each(["NIROO_WEB_SESSION_SECRET", "NIROO_WEB_CLIENT_SECRET"])(
    "does not start with a missing, short or development %s",
    (name) => {
      for (const bad of [undefined, "", "short", "dev-only-session-secret-change-me-000000"]) {
        expect(() => checkProduction({ ...live, [name]: bad })).toThrow(name);
      }
    },
  );

  it("does not start on a local or plain address", () => {
    for (const bad of [undefined, "http://localhost:3000", "http://product.example"]) {
      expect(() => checkProduction({ ...live, NIROO_WEB_PUBLIC_URL: bad })).toThrow(
        "NIROO_WEB_PUBLIC_URL",
      );
    }
  });

  it("leaves a build and a local run alone", () => {
    const build = { NEXT_PHASE: "phase-production-build", ENVIRONMENT: "production" };
    expect(() => checkProduction(build)).not.toThrow();
    const local = { NODE_ENV: "production", NIROO_WEB_PUBLIC_URL: "http://localhost:3000" };
    expect(() => checkProduction(local)).not.toThrow();
    expect(() => checkProduction({ NODE_ENV: "development" })).not.toThrow();
  });
});
