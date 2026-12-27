import { pkceChallenge, randomToken, seal, unseal } from "@/lib/crypto";
import { readSession, sealSession } from "@/lib/session";

const SECRET = "s".repeat(40);

describe("session crypto", () => {
  it("round-trips an encrypted session", async () => {
    const token = await sealSession(
      {
        accessToken: "a",
        refreshToken: "r",
        expiresAt: 1,
        sub: "u1",
        name: "Sara",
        phone: "+989121234567",
        business: "biz_1",
      },
      SECRET,
    );
    expect(token.split(".")).toHaveLength(5);
    expect(token).not.toContain("Sara");
    const session = await readSession(token, SECRET);
    expect(session).toMatchObject({ sub: "u1", name: "Sara", business: "biz_1" });
  });

  it("rejects tampered or foreign tokens", async () => {
    const token = await seal({ hello: "world" }, SECRET, 60);
    expect(await unseal(token, "another-secret-entirely-000000000")).toBeNull();
    expect(await unseal(`${token.slice(0, -2)}xx`, SECRET)).toBeNull();
    expect(await readSession(undefined, SECRET)).toBeNull();
  });

  it("derives PKCE challenges per RFC 7636", async () => {
    expect(await pkceChallenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk")).toBe(
      "E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
    );
    expect(randomToken()).toMatch(/^[A-Za-z0-9_-]{43}$/);
  });
});
