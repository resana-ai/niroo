import { afterEach, describe, expect, it, vi } from "vitest";
import { copilotUrl } from "@/lib/copilot";

describe("copilotUrl", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("is null outside the Resana Hire Stack", () => {
    vi.stubEnv("RESANA_COPILOT_URL", "");
    expect(copilotUrl()).toBeNull();
  });

  it("ignores an address that is not http(s)", () => {
    vi.stubEnv("RESANA_COPILOT_URL", "javascript:alert(1)");
    expect(copilotUrl()).toBeNull();
  });

  it("returns Core's copilot address on the stack", () => {
    vi.stubEnv("RESANA_COPILOT_URL", "https://core.example.com/copilot");
    expect(copilotUrl()).toBe("https://core.example.com/copilot");
  });
});
