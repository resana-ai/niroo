import { devices, expect, type Page, test } from "@playwright/test";
import { openForCapture } from "./media-theme";

// A full-page screenshot does not scroll the viewport. Visit every drawing as a
// reader would, including those outside the phone's initial intersection area.
async function visitLandingArt(page: Page) {
  const stages = page.locator("#workflow article");
  await expect(stages).toHaveCount(3);
  for (const section of [...(await stages.all()), page.locator("#resource-map")]) {
    await section.scrollIntoViewIfNeeded();
    await expect(section.locator("svg[data-live]")).toBeVisible();
  }
  await expect(page.locator("#resource-map a[data-pin]")).toHaveCount(3);
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: "instant" }));
  await expect(page.getByRole("heading", { level: 1 })).toBeInViewport();
}

const pages = [
  { name: "landing", path: "/", ready: { role: "heading" as const, level: 1 } },
  { name: "report", path: "/report", ready: { role: "heading" as const, level: 1 } },
  { name: "job-not-found", path: "/j/NOPE00", ready: { role: "heading" as const, level: 1 } },
];

for (const colorScheme of ["light", "dark"] as const) {
  for (const target of pages) {
    test(`${target.name} looks right in ${colorScheme} mode`, async ({ browser }) => {
      const context = await browser.newContext({
        viewport: { width: 1280, height: 800 },
        colorScheme,
        locale: "en-US",
        timezoneId: "Asia/Tehran",
        reducedMotion: "reduce",
      });
      const page = await context.newPage();
      await openForCapture(page, target.path, colorScheme);
      await expect(page.getByRole(target.ready.role, { level: target.ready.level })).toBeVisible();
      await page.evaluate(() => document.fonts.ready);
      if (target.name === "landing") await visitLandingArt(page);
      await expect(page).toHaveScreenshot(`${target.name}-${colorScheme}.png`, { fullPage: true });
      await context.close();
    });
  }
}

test("landing looks right on a phone", async ({ browser }) => {
  const context = await browser.newContext({
    ...devices["Pixel 7"],
    locale: "en-US",
    timezoneId: "Asia/Tehran",
    reducedMotion: "reduce",
  });
  const page = await context.newPage();
  await openForCapture(page, "/", "dark");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  await visitLandingArt(page);
  await expect(page).toHaveScreenshot("landing-phone.png", { fullPage: true });
  await context.close();
});
