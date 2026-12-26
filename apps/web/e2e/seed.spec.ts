import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { lastFrom, ownerAnswer, phone, signIn } from "./support";

const OUT = path.resolve(import.meta.dirname, "../test-results/open-job-code");

test("seed: an owner publishes a job that stays open", async ({ page }) => {
  test.setTimeout(180_000);
  await signIn(page, phone(), "Lighthouse Owner");
  await page.getByLabel("Business name").fill("Golrang Bakery");
  await page.getByLabel("City").fill("Tehran");
  await page.getByLabel("Neighborhood").fill("Tajrish");
  await page.getByRole("button", { name: "Create business" }).click();
  await page.getByRole("button", { name: "Start your first hire" }).click();
  const input = page.getByLabel("Message to Niroo");
  await input.fill("I need a cashier for the morning shift in Tehran, Tajrish");
  await input.press("Enter");
  await expect(page).toHaveURL(/\/hires\/hire_[A-Z0-9]+$/, { timeout: 30_000 });
  const hireId = page.url().split("/").at(-1);
  const ready = page.getByText("The ad is ready to publish");
  for (let turn = 0; turn < 8 && !(await ready.isVisible()); turn += 1) {
    const before = await page.locator('[data-from="niroo"]').count();
    await input.fill(ownerAnswer(await lastFrom(page, "niroo")));
    await input.press("Enter");
    await expect
      .poll(
        async () =>
          (await ready.isVisible()) || (await page.locator('[data-from="niroo"]').count()) > before,
        { timeout: 30_000 },
      )
      .toBe(true);
  }
  await page.getByRole("button", { name: "Approve & publish" }).click();
  await expect(page.getByText(/^Published/)).toBeVisible();
  await page.goto(`/hires/${hireId}/ad`);
  const href = await page
    .getByRole("link", { name: "Open the public job page" })
    .getAttribute("href");
  const code = href?.match(/\/j\/([A-Za-z0-9_-]+)/)?.[1] ?? "";
  expect(code).not.toBe("");
  mkdirSync(path.dirname(OUT), { recursive: true });
  writeFileSync(OUT, code);
});
