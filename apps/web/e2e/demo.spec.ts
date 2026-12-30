import { mkdirSync, renameSync } from "node:fs";
import path from "node:path";
import { pathToFileURL } from "node:url";
import { type BrowserContext, devices, expect, type Page, test } from "@playwright/test";
import { openForCapture, setCaptureTheme } from "./media-theme";
import { lastFrom, ownerAnswer, phone, screenByApi, signIn } from "./support";

const MEDIA = path.resolve(import.meta.dirname, "../../../docs/media");
const DESKTOP = { width: 1280, height: 800 };
const SOCIAL = path.resolve(import.meta.dirname, "../../../docs/social/preview.html");

test.describe.configure({ mode: "serial" });

async function shot(page: Page, name: string) {
  await page.waitForLoadState("networkidle");
  let previous = -1;
  await expect
    .poll(async () => {
      const current = await page.evaluate(() => window.scrollY);
      const settled = current === previous;
      previous = current;
      return settled;
    })
    .toBe(true);
  await page.screenshot({ path: path.join(MEDIA, `${name}.png`) });
}

async function keepVideo(context: BrowserContext, page: Page, name: string) {
  const video = page.video();
  await context.close();
  if (video) renameSync(await video.path(), path.join(MEDIA, `${name}.webm`));
}

test("demo media: owner and candidate journeys", async ({ browser, request }) => {
  test.setTimeout(300_000);
  mkdirSync(MEDIA, { recursive: true });
  const base = { locale: "en-US", timezoneId: "Asia/Tehran", deviceScaleFactor: 2 } as const;

  for (const colorScheme of ["light", "dark"] as const) {
    const context = await browser.newContext({ ...base, viewport: DESKTOP, colorScheme });
    const page = await context.newPage();
    await openForCapture(page, "/", colorScheme);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await shot(page, `landing-${colorScheme}`);
    await context.close();
  }

  const ownerContext = await browser.newContext({
    ...base,
    viewport: DESKTOP,
    colorScheme: "light",
    recordVideo: { dir: test.info().outputPath("video"), size: DESKTOP },
  });
  const owner = await ownerContext.newPage();
  await setCaptureTheme(owner, "light");
  await signIn(owner, phone(), "Reza Rezaei");
  await owner.getByLabel("Business name").fill("Narenj Cafe");
  await expect(owner.locator("html")).toHaveAttribute("data-theme", "light");
  await owner.getByLabel("City").fill("Shiraz");
  await owner.getByLabel("Neighborhood").fill("Zand Street");
  await owner.getByRole("button", { name: "Create business" }).click();
  await owner.getByRole("button", { name: "Start your first hire" }).click();
  const input = owner.getByLabel("Message to Niroo");
  await input.pressSequentially(
    "I need an experienced barista for the evening shift in Shiraz, Zand Street",
    {
      delay: 18,
    },
  );
  await input.press("Enter");
  await expect(owner).toHaveURL(/\/hires\/hire_[A-Z0-9]+$/, { timeout: 30_000 });
  const hireId = owner.url().split("/").at(-1);
  const ready = owner.getByText("The ad is ready to publish");
  for (let turn = 0; turn < 8 && !(await ready.isVisible()); turn += 1) {
    const before = await owner.locator('[data-from="niroo"]').count();
    await input.pressSequentially(ownerAnswer(await lastFrom(owner, "niroo")), { delay: 18 });
    await input.press("Enter");
    await expect
      .poll(
        async () =>
          (await ready.isVisible()) ||
          (await owner.locator('[data-from="niroo"]').count()) > before,
        { timeout: 30_000 },
      )
      .toBe(true);
  }
  await shot(owner, "intake");
  await owner.getByRole("button", { name: "Approve & publish" }).click();
  await expect(owner.getByText(/^Published/)).toBeVisible();
  await owner.goto(`/hires/${hireId}/ad`);
  const href = await owner
    .getByRole("link", { name: "Open the public job page" })
    .getAttribute("href");
  const code = href?.match(/\/j\/([A-Za-z0-9_-]+)/)?.[1] ?? "";
  await shot(owner, "ad");

  for (const [name, strong] of [
    ["Sara Karimi", true],
    ["Ali Mohammadi", true],
    ["Mina Radan", true],
    ["Reza Ahmadi", false],
  ] as const) {
    await screenByApi(request, code, name, strong);
  }
  const shortlist = `/hires/${hireId}/shortlist`;
  await openForCapture(owner, shortlist, "light");
  const build = owner.getByRole("button", { name: /Build it now/ });
  if (await build.isVisible()) await build.click();
  await expect(owner.locator("li").filter({ hasText: "Sara" }).first()).toBeVisible({
    timeout: 30_000,
  });
  await shot(owner, "screenshot-light");
  await openForCapture(owner, shortlist, "dark");
  await expect(owner.locator("li").filter({ hasText: "Sara" }).first()).toBeVisible();
  await shot(owner, "screenshot-dark");
  await openForCapture(owner, shortlist, "light");
  await owner.getByRole("link", { name: "View profile" }).first().click();
  await expect(owner.getByText("What the answers show")).toBeVisible();
  await shot(owner, "candidate");
  await keepVideo(ownerContext, owner, "demo-owner");

  const mobileContext = await browser.newContext({
    ...devices["Pixel 7"],
    ...base,
    colorScheme: "light",
    recordVideo: { dir: test.info().outputPath("mobile"), size: { width: 412, height: 915 } },
  });
  const candidate = await mobileContext.newPage();
  await openForCapture(candidate, `/j/${code}`, "light");
  await expect(candidate.getByRole("heading", { level: 1 })).toContainText("Barista");
  await shot(candidate, "mobile-job");
  await candidate.getByLabel("Your name").fill("Parisa Noori");
  await candidate.getByRole("button", { name: "Start the chat" }).click();
  await expect(candidate).toHaveURL(/\/c\/[A-Za-z0-9_-]+$/, { timeout: 60_000 });
  await candidate.getByRole("button", { name: "I agree" }).click();
  await expect(candidate.locator('[data-from="niroo"]').filter({ hasText: /\(1 of/ })).toBeVisible({
    timeout: 30_000,
  });
  await candidate.locator('[data-from="niroo"]').last().getByRole("button").first().click();
  await expect(candidate.locator('[data-from="niroo"]').filter({ hasText: /\(2 of/ })).toBeVisible({
    timeout: 30_000,
  });
  await shot(candidate, "mobile-chat");
  await keepVideo(mobileContext, candidate, "demo-candidate");
});

test("social preview card", async ({ browser }) => {
  mkdirSync(MEDIA, { recursive: true });
  const context = await browser.newContext({ viewport: { width: 1280, height: 640 } });
  const page = await context.newPage();
  await page.goto(pathToFileURL(SOCIAL).href);
  await page.evaluate(() => document.fonts.ready);
  await expect(page.getByRole("heading", { name: "Niroo" })).toBeVisible();
  await page.screenshot({ path: path.join(MEDIA, "social-preview.png") });
  await context.close();
});
