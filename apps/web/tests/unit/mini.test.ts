import { launchData, MINI_HOME, miniLogin, miniTarget } from "@/lib/mini";

describe("mini app launch", () => {
  it("reads Telegram's launch data from the hash", () => {
    const data = "query_id=AAQ&user=%7B%22id%22%3A7%7D&auth_date=1&hash=abc";
    const hash = `#tgWebAppData=${encodeURIComponent(data)}&tgWebAppVersion=8.0&tgWebAppPlatform=ios`;
    expect(launchData(hash)).toBe(data);
    expect(launchData("#tgWebAppVersion=8.0")).toBeNull();
    expect(launchData("")).toBeNull();
    expect(launchData("#tgWebAppData=x")).toBeNull();
  });

  it("resumes an allowed destination in the current language without launch data", () => {
    const to = "/approvals#qa_item";
    const params = new URLSearchParams({ to, tgWebAppData: "synthetic", init_data: "synthetic" });
    const login = new URL(miniLogin(params.toString(), "fa"), "http://niroo.test");
    expect(login.pathname).toBe("/auth/login");
    expect(Object.fromEntries(login.searchParams)).toEqual({ next: to, locale: "fa" });
    expect(miniLogin("?to=//example.invalid", "en")).toBe(miniLogin("", "en"));
  });

  it("only opens the owner's own pages", () => {
    expect(miniTarget("/approvals#pa_1")).toBe("/approvals#pa_1");
    expect(miniTarget("/hires/hire_1/shortlist")).toBe("/hires/hire_1/shortlist");
    expect(miniTarget("/candidates/c1?tab=notes")).toBe("/candidates/c1?tab=notes");
    for (const bad of [
      null,
      "",
      "https://evil.example/approvals",
      "//evil.example",
      "/login",
      "/\\evil",
      "/approvalsx",
    ]) {
      expect(miniTarget(bad)).toBe(MINI_HOME);
    }
  });
});
