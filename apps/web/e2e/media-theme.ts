import { expect, type Page, test } from "@playwright/test";
import { THEME_COOKIE } from "../src/lib/theme";

export async function setCaptureTheme(page: Page, theme: "dark" | "light") {
  const url = new URL("/", test.info().project.use.baseURL).href;
  await page.context().addCookies([{ name: THEME_COOKIE, value: theme, url }]);
}

export async function openForCapture(page: Page, target: string, theme: "dark" | "light") {
  await setCaptureTheme(page, theme);
  await page.goto(target);
  await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
}
