import { createHash } from "node:crypto";
import { leadingZeroBits, solve } from "@/lib/pow";

describe("proof of work", () => {
  it("counts leading zero bits", () => {
    expect(leadingZeroBits(new Uint8Array([0xff]))).toBe(0);
    expect(leadingZeroBits(new Uint8Array([0x0f]))).toBe(4);
    expect(leadingZeroBits(new Uint8Array([0x00, 0x01]))).toBe(15);
    expect(leadingZeroBits(new Uint8Array([0x00, 0x00]))).toBe(16);
  });

  it("finds a nonce the server would accept", async () => {
    const challenge = "1760000000.c2FsdA.10.mac";
    const nonce = await solve(challenge, 10);
    const digest = createHash("sha256").update(`${challenge}:${nonce}`).digest();
    expect(leadingZeroBits(new Uint8Array(digest))).toBeGreaterThanOrEqual(10);
  });

  it("stops when aborted", async () => {
    const controller = new AbortController();
    controller.abort();
    await expect(solve("x", 30, { signal: controller.signal })).rejects.toThrow("aborted");
  });
});
