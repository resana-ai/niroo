import { expect, test } from "@playwright/test";
import { accessible } from "./support";

test("the landing page is English, left-to-right and accessible", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("dir", "ltr");
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await expect(page.getByText(/[\u0600-\u06ff]/)).toHaveCount(0);
  await accessible(page);
});

test("old /en links still land on the English site", async ({ page }) => {
  await page.goto("/en");
  await expect(page).toHaveURL(/\/$/);
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
});

test("the theme toggle switches to dark mode and remembers it", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await page.goto("/");
  const root = page.locator("html");
  const toggle = page.getByRole("button", { name: /^Theme: / });
  await expect(toggle).toHaveAccessibleName("Theme: dark");
  await expect(root).toHaveAttribute("data-theme", "dark");
  await toggle.click();
  await expect(toggle).toHaveAccessibleName("Theme: light");
  await expect(root).toHaveAttribute("data-theme", "light");
  await toggle.click();
  await expect(toggle).toHaveAccessibleName("Theme: system");
  await expect(root).toHaveAttribute("data-theme", "light");
  await page.reload();
  await expect(toggle).toHaveAccessibleName("Theme: system");
  await expect(root).toHaveAttribute("data-theme", "light");
  await toggle.click();
  await expect(toggle).toHaveAccessibleName("Theme: dark");
  await expect(root).toHaveAttribute("data-theme", "dark");
  await page.reload();
  await expect(toggle).toHaveAccessibleName("Theme: dark");
  await expect(root).toHaveAttribute("data-theme", "dark");
  await accessible(page);
});

test("signed-out visitors are sent to sign in for owner pages", async ({ page }) => {
  await page.goto("/hires");
  await expect(page).toHaveURL(/\/login\?flow=/);
  await expect(page.getByLabel("Mobile number")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Sign in to Niroo" })).toBeVisible();
  await accessible(page);
});

test("unknown job links show a helpful not-found page", async ({ page }) => {
  const response = await page.goto("/j/NOPE00");
  expect(response?.status()).toBe(404);
  await expect(page.getByRole("link", { name: "Home" })).toBeVisible();
});

test("the abuse report form is reachable and accessible", async ({ page }) => {
  await page.goto("/report?code=ABC123");
  await expect(page.getByLabel("Ad link or code")).toHaveValue("ABC123");
  await accessible(page);
});

test("pages carry a fresh nonce-based Content-Security-Policy and obey it", async ({ page }) => {
  const violations: string[] = [];
  page.on("console", (message) => {
    if (/Content Security Policy|Refused to/i.test(message.text())) violations.push(message.text());
  });
  const first = await page.goto("/");
  const policy = first?.headers()["content-security-policy"] ?? "";
  expect(policy).toMatch(/script-src 'self' 'nonce-[A-Za-z0-9+/=]+' 'strict-dynamic'/);
  expect(policy).toContain("frame-ancestors 'none'");
  expect(policy).toContain("object-src 'none'");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const scripts = await page.evaluate(() =>
    Array.from(document.scripts).map((s) => ({ inline: !s.src, nonce: s.nonce })),
  );
  const nonce = policy.match(/'nonce-([^']+)'/)?.[1];
  expect(scripts.filter((s) => s.inline).every((s) => s.nonce === nonce)).toBe(true);
  const second = await page.goto("/report");
  expect(second?.headers()["content-security-policy"]).not.toBe(policy);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  expect(violations).toEqual([]);
});
