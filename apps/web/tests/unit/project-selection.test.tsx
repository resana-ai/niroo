import { fireEvent, render, screen, within } from "@testing-library/react";
import { NextRequest } from "next/server";
import { expect, it } from "vitest";
import { CopilotLauncher } from "@/components/copilot-launcher";
import { env } from "@/lib/env";
import { SESSION_COOKIE, sealSession, sessionFromTokens } from "@/lib/session";
import proxy from "@/proxy";

it.each([
  ["/", "en"],
  ["/fa", "fa"],
])("keeps a signed-in owner in the dashboard at %s", async (path, locale) => {
  const session = sessionFromTokens({
    access_token: "h.e30.s",
    refresh_token: "r1",
    expires_in: 900,
  });
  const cookie = `${SESSION_COOKIE}=${await sealSession(session, env.sessionSecret)}`;
  const request = new NextRequest(`http://niroo.test${path}?source=bookmark`, {
    headers: { cookie },
  });
  const response = await proxy(request);
  const rewrite = new URL(response.headers.get("x-middleware-rewrite") ?? "");
  expect(rewrite.pathname).toBe(`/${locale}/home`);
  expect(rewrite.searchParams.get("source")).toBe("bookmark");
  expect(response.headers.get("x-middleware-next")).toBeNull();
  const guest = await proxy(new NextRequest(`http://niroo.test${path}`));
  expect(guest.headers.get("x-middleware-rewrite") ?? "").not.toContain("/home");
});

it("selects a repeated role by manager from the second page and retains it through a miss", () => {
  const items = Array.from({ length: 149 }, (_, i) => ({
    value: "hire_" + String(i + 1).padStart(26, "0"),
    label: i === 148 ? "Cashier · شیراز · کیمیا مدیر" : "Cashier · Tehran",
  }));
  render(
    <CopilotLauncher
      dashboard
      items={items}
      base="https://core.example/copilot"
      org="org_06H5K1P585V259SWNFDK6AWE3R"
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: "Review a hiring project" }));
  const field = screen.getByRole("searchbox");
  const select = screen.getByRole("combobox");
  const target = items[148]!.value;
  for (const query of ["شيراز", "كِيميا", "مدیر Cashier", "۰۰۰۱۴۹"]) {
    fireEvent.change(field, { target: { value: query } });
    expect(within(select).getAllByRole("option")).toHaveLength(2);
    expect(screen.getByRole("status").textContent).toContain("1 match");
  }
  fireEvent.change(select, { target: { value: target } });
  fireEvent.change(field, { target: { value: "not visible" } });
  expect(select).toHaveValue(target);
  expect(screen.getByRole("status").textContent).toContain("0 matches");
  const link = screen.getByRole("link").getAttribute("href")!;
  expect(new URL(link).hash).toBe(`#hire_id=${target}`);
  expect(decodeURIComponent(link)).not.toContain("کیمیا");
  fireEvent.click(screen.getByRole("button", { name: "فارسی" }));
  expect(select).toHaveValue(target);
  expect(screen.getByRole("status").textContent).toContain("انتخاب فعلی حفظ شد");
});
