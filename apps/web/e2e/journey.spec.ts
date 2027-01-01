import { randomInt } from "node:crypto";
import { type Browser, expect, type Page, test } from "@playwright/test";
import {
  accessible,
  answerFor,
  ASKS_NAME,
  completeSignIn,
  FINISHED,
  lastFrom,
  MINI_APP_TOKEN,
  miniUrl,
  ownerAnswer,
  PERSIAN,
  phone,
  screenByApi,
  signIn,
} from "./support";

test.describe.configure({ mode: "serial" });

const RUN = Date.now().toString(36).slice(-4);
const BUSINESS = `Narenj Cafe ${RUN}`;

interface Shared {
  owner: Page;
  hireId: string;
  code: string;
  candidateToken: string;
  candidate: Page;
  declinedToken: string;
}

const shared: Partial<Shared> = {};
const violations: string[] = [];

async function newPage(browser: Browser, options: Parameters<Browser["newContext"]>[0] = {}) {
  const context = await browser.newContext({
    locale: "en-US",
    timezoneId: "Asia/Tehran",
    reducedMotion: "reduce",
    ...options,
  });
  const page = await context.newPage();
  page.on("console", (message) => {
    if (/Content Security Policy|Refused to/i.test(message.text())) {
      violations.push(`${page.url()}: ${message.text()}`);
    }
  });
  return page;
}

test("S1 — the owner signs in, sets up the business and publishes a fair ad", async ({
  browser,
}) => {
  const owner = await newPage(browser);
  shared.owner = owner;
  await signIn(owner, phone(), "Mr Rezaei");
  await expect(owner).toHaveURL(/\/start$/);
  await accessible(owner);

  await owner.getByLabel("Business name").fill(BUSINESS);
  await owner.getByLabel("City").fill("Shiraz");
  await owner.getByLabel("Neighborhood").fill("Zand Street");
  await owner.getByRole("button", { name: "Create business" }).click();
  await expect(owner.getByText("Your business is ready")).toBeVisible();
  await owner.getByRole("button", { name: "Start your first hire" }).click();
  await expect(owner).toHaveURL(/\/hires\/new$/);

  const input = owner.getByLabel("Message to Niroo");
  await input.fill(
    "I need an experienced barista for the evening shift, men only and under 25, Shiraz, Zand Street",
  );
  await input.press("Enter");
  await expect(owner).toHaveURL(/\/hires\/hire_[A-Z0-9]+$/, { timeout: 30_000 });
  await expect(owner.locator('[data-from="niroo"]').first()).toBeVisible();
  const refusal = owner
    .locator('[data-from="niroo"]')
    .filter({ hasText: /won't put|never a requirement/ });
  await expect(refusal.first()).toBeVisible();
  shared.hireId = owner.url().split("/").at(-1);

  const ready = owner.getByText("The ad is ready to publish");
  for (let turn = 0; turn < 8 && !(await ready.isVisible()); turn += 1) {
    await expect(owner.getByRole("button", { name: "Send" })).not.toHaveAttribute(
      "aria-busy",
      "true",
    );
    const before = await owner.locator('[data-from="niroo"]').count();
    await input.fill(ownerAnswer(await lastFrom(owner, "niroo")));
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
  await expect(ready).toBeVisible();
  await expect(owner.locator('[data-from="niroo"]').filter({ hasText: PERSIAN })).toHaveCount(0);
  await owner.getByRole("button", { name: "Approve & publish" }).click();
  await expect(owner.getByText(/^Published/)).toBeVisible();

  await owner.goto(`/hires/${shared.hireId}/ad`);
  await expect(owner.getByText("Approved").first()).toBeVisible();
  await expect(
    owner.getByText("Fairness and safety checks passed; the ad is clean."),
  ).toBeVisible();
  await expect(owner.getByText(/Hiring: Barista/).first()).toBeVisible();
  const href = await owner
    .getByRole("link", { name: "Open the public job page" })
    .getAttribute("href");
  shared.code = href?.match(/\/j\/([A-Za-z0-9_-]+)/)?.[1];
  expect(shared.code).toBeTruthy();
  await accessible(owner);
});

test("mini app — a new owner opens Niroo from a Telegram button and signs in once", async ({
  browser,
}) => {
  expect(MINI_APP_TOKEN, "NIROO_MINI_APP_TOKEN must match the identity service").not.toBe("");
  const telegramUser = randomInt(500_000, 900_000);
  const first = await newPage(browser);
  await first.goto(miniUrl(telegramUser, "/approvals"));
  await expect(first).toHaveURL(/\/login\?flow=/);
  await completeSignIn(first, phone(), "Mrs Ahmadi");
  await expect(first).toHaveURL(/\/start$/);
  await expect(first.getByLabel("Business name")).toBeVisible();
  await first.context().close();

  const again = await newPage(browser);
  await again.goto(miniUrl(telegramUser, "/approvals"));
  await expect(again).toHaveURL(/\/start$/);
  await expect(again.getByLabel("Business name")).toBeVisible();
  await again.context().close();

  const forged = await newPage(browser);
  await forged.goto(miniUrl(telegramUser, "/approvals", "123:not-the-bot"));
  await expect(
    forged.getByRole("heading", { name: "We couldn't sign you in from Telegram" }),
  ).toBeVisible();
  await accessible(forged);
  await forged.goto("/mini");
  await expect(forged.getByRole("heading", { name: "Open this from the Niroo bot" })).toBeVisible();
  await forged.context().close();
});

test("S2 — a candidate applies from the job page and is screened in the web chat", async ({
  browser,
  request,
}) => {
  const candidate = await newPage(browser, {
    viewport: { width: 412, height: 915 },
    isMobile: true,
    hasTouch: true,
  });
  shared.candidate = candidate;
  await candidate.goto(`/j/${shared.code}`);
  await expect(candidate.getByRole("heading", { level: 1 })).toContainText("Barista");
  await expect(candidate.getByText(/men only|under 25/i)).toHaveCount(0);
  await expect(candidate.getByText(PERSIAN)).toHaveCount(0);
  await accessible(candidate);

  await candidate.getByLabel("Your name").fill("Sara Karimi");
  await candidate.getByLabel("Mobile (optional)").fill(phone());
  await candidate.getByRole("button", { name: "Start the chat" }).click();
  await expect(candidate).toHaveURL(/\/c\/[A-Za-z0-9_-]+$/, { timeout: 60_000 });
  shared.candidateToken = candidate.url().split("/").at(-1);

  await expect(candidate.getByText("an AI assistant", { exact: false }).first()).toBeVisible({
    timeout: 30_000,
  });
  await candidate.getByRole("button", { name: "I agree" }).click();
  const done = candidate.locator('[data-from="niroo"]').filter({ hasText: FINISHED });
  for (let turn = 0; turn < 12 && !(await done.count()); turn += 1) {
    const last = candidate.locator('[data-from="niroo"]').last();
    await expect(last.locator("button:disabled")).toHaveCount(0);
    const before = await candidate.locator('[data-from="niroo"]').count();
    const option = last.locator("button:enabled");
    const text = await last.innerText();
    if (await option.count()) {
      await option.first().click();
    } else if (ASKS_NAME.test(text)) {
      await candidate.getByLabel("Message text").fill("Sara Karimi");
      await candidate.getByLabel("Message text").press("Enter");
    } else {
      await candidate.getByLabel("Message text").fill(answerFor(text, true));
      await candidate.getByLabel("Message text").press("Enter");
    }
    await expect
      .poll(
        async () =>
          (await done.count()) > 0 ||
          (await candidate.locator('[data-from="niroo"]').count()) > before,
        { timeout: 30_000 },
      )
      .toBe(true);
  }
  await expect(done.first()).toBeVisible();
  await expect(candidate.getByText(/^(\d) of \1 questions$/)).toBeVisible();
  await expect(candidate.locator('[data-from="niroo"]').filter({ hasText: PERSIAN })).toHaveCount(
    0,
  );

  await screenByApi(request, shared.code ?? "", "Ali Mohammadi", true);
  shared.declinedToken = await screenByApi(request, shared.code ?? "", "Mina Radan", true);
  await screenByApi(request, shared.code ?? "", "Reza Ahmadi", false);
});

test("S3 — the owner reviews evidence-based assessments and picks people for interviews", async () => {
  const owner = shared.owner as Page;
  await owner.goto(`/hires/${shared.hireId}/candidates`);
  await expect
    .poll(
      async () => {
        await owner.reload();
        return owner.getByRole("link").filter({ hasText: "Screened" }).count();
      },
      { timeout: 90_000, intervals: [2_000] },
    )
    .toBe(4);
  await expect
    .poll(
      async () => {
        await owner.reload();
        return owner.getByRole("link").filter({ hasText: "Reza" }).innerText();
      },
      { timeout: 60_000, intervals: [2_000] },
    )
    .toContain("Weak");
  await accessible(owner);

  await owner.getByRole("link", { name: /Sara/ }).first().click();
  await expect(owner.getByText("What the answers show")).toBeVisible();
  await expect(
    owner.getByText("Age, gender, ethnicity, religion and looks are never part of the assessment."),
  ).toBeVisible();
  await expect(owner.getByRole("main").getByText(PERSIAN)).toHaveCount(0);
  await owner.getByLabel("New note").fill("Friendly and clear in the chat");
  await owner.getByRole("button", { name: "Add note" }).click();
  await expect(owner.getByText("Friendly and clear in the chat")).toBeVisible();
  await accessible(owner);

  await owner.goto(`/hires/${shared.hireId}/shortlist`);
  const build = owner.getByRole("button", { name: /Build it now/ });
  if (await build.isVisible()) await build.click();
  const sara = owner.locator("li").filter({ hasText: "Sara" }).first();
  await expect(sara).toBeVisible({ timeout: 30_000 });
  await expect(owner.locator("li").filter({ hasText: "Reza" }).getByRole("radio")).toHaveCount(0);
  await sara.getByRole("radio", { name: "Interview" }).click();
  await expect(sara.getByRole("radio", { name: "Interview" })).toHaveAttribute(
    "aria-checked",
    "true",
  );
  await accessible(owner);
});

test("S4 — free hours become interview options the candidate books", async () => {
  const owner = shared.owner as Page;
  await owner.goto("/settings/availability");
  await owner
    .getByLabel("Set your interview hours", { exact: true })
    .fill("Saturday to Thursday, 9 am to 9 pm");
  await owner.getByRole("button", { name: "Preview hours" }).click();
  const preview = owner.getByRole("status").filter({ hasText: "Review these hours" });
  await expect(preview).toBeVisible();
  await expect(preview).toContainText("Saturday 09:00–21:00");
  await expect(preview).toContainText("Thursday 09:00–21:00");
  await preview.getByRole("button", { name: "Save these hours" }).click();
  await expect(owner.getByText("Interview hours saved")).toBeVisible();
  await accessible(owner);

  await owner.goto(`/hires/${shared.hireId}/shortlist`);
  await owner.getByRole("button", { name: "Propose times" }).click();
  await expect(owner.getByText(/Invitations (sent|are ready)/)).toBeVisible();
  if (await owner.getByRole("link", { name: "Go to approvals" }).isVisible()) {
    await owner.getByRole("link", { name: "Go to approvals" }).click();
    const card = owner.locator("article").filter({ hasText: /invit/i }).first();
    await card.getByRole("button", { name: "Approve" }).click();
    await expect(owner.getByText("You're all caught up")).toBeVisible();
    await owner.getByRole("link", { name: "History" }).click();
    await expect(
      owner
        .locator("article")
        .filter({ hasText: /invit/i })
        .first()
        .getByText(/^(Approved|Done)$/),
    ).toBeVisible();
  }

  const candidate = shared.candidate as Page;
  await expect
    .poll(
      async () => {
        await candidate.goto(`/c/${shared.candidateToken}`);
        return candidate.getByText("Pick an interview time").count();
      },
      { timeout: 60_000, intervals: [2_000] },
    )
    .toBe(1);
  await accessible(candidate, ["[aria-live]"]);
  await candidate
    .getByRole("region", { name: "Pick an interview time" })
    .getByRole("button")
    .first()
    .click();
  await expect(candidate.getByText("Interview time booked")).toBeVisible();
  await candidate
    .getByRole("region", { name: "Your interview" })
    .getByRole("button", { name: "I'll be there" })
    .click();
  await expect(candidate.getByText("Attendance confirmed")).toBeVisible();

  await owner.goto(`/hires/${shared.hireId}/interviews`);
  await expect(
    owner.locator("li").filter({ hasText: "Sara" }).getByText("Confirmed"),
  ).toBeVisible();
});

test("settings — the owner offers a talent pool and sees always-on needs Plus", async () => {
  const owner = shared.owner as Page;
  await owner.goto(`/hires/${shared.hireId}`);
  await expect(owner.getByRole("switch", { name: "Always on" })).toBeDisabled();
  await expect(owner.getByText("Always-on roles come with Niroo Plus.")).toBeVisible();

  await owner.goto("/settings");
  await owner
    .getByRole("navigation", { name: "Settings sections" })
    .getByRole("link", { name: "Talent pool" })
    .click();
  await expect(owner).toHaveURL(/\/settings\/pool$/);
  await expect(owner.getByText("Nobody in your pool yet")).toBeVisible();
  const toggle = owner.getByRole("switch", { name: "Offer the talent pool" });
  await expect(toggle).toHaveAttribute("aria-checked", "false");
  await toggle.click();
  await expect(owner.getByText("Talent pool turned on")).toBeVisible();
  await owner.reload();
  await expect(toggle).toHaveAttribute("aria-checked", "true");
  await accessible(owner);
});

test("a read-only colleague joins from an invite link and can look but not act", async ({
  browser,
}) => {
  const owner = shared.owner as Page;
  await owner.goto("/settings/members");
  await owner.getByRole("button", { name: "Invite a teammate" }).click();
  await owner.getByLabel("Teammate's name").fill("Nasrin");
  await owner.getByRole("button", { name: "Create invite link" }).click();
  await expect(owner.getByText("Send this link to your teammate. It works once.")).toBeVisible();
  const link = new URL(
    (await owner.locator("code").filter({ hasText: "/invite/" }).innerText()).trim(),
  );
  await owner.getByRole("button", { name: "Done" }).click();

  const viewer = await newPage(browser);
  await viewer.goto(link.pathname);
  await expect(viewer).toHaveURL(/\/login\?flow=/);
  await completeSignIn(viewer, phone(), "Nasrin");
  await expect(viewer).toHaveURL(link.pathname);
  await expect(viewer.getByRole("heading", { name: `Join ${BUSINESS} on Niroo` })).toBeVisible();
  await expect(viewer.getByText("View only", { exact: true })).toBeVisible();
  await accessible(viewer);
  await viewer.getByRole("button", { name: `Join ${BUSINESS}` }).click();
  await expect(viewer).toHaveURL(/\/hires$/);
  await expect(viewer.getByText("View only: you can look but not change anything")).toBeVisible();
  await expect(viewer.getByRole("link", { name: "New hire" })).toHaveCount(0);

  await viewer.goto(`/hires/${shared.hireId}`);
  await expect(viewer.getByText(/Hiring: Barista|Barista/).first()).toBeVisible();
  await expect(viewer.getByRole("switch", { name: "Always on" })).toHaveCount(0);
  await viewer.goto(`/hires/${shared.hireId}/candidates`);
  await viewer.getByRole("link", { name: /Sara/ }).first().click();
  await expect(viewer.getByRole("heading", { name: /Sara/ }).first()).toBeVisible();
  await expect(viewer.getByRole("button", { name: "Hire", exact: true })).toHaveCount(0);
  await expect(viewer.getByRole("main").getByText(/\+98\d{10}/)).toHaveCount(0);
  await accessible(viewer);

  await viewer.goto("/settings");
  await expect(viewer).toHaveURL(/\/settings\/notifications$/);
  const sections = viewer.getByRole("navigation", { name: "Settings sections" });
  await expect(sections.getByRole("link")).toHaveCount(1);
  await viewer.goto("/settings/members");
  await expect(viewer).toHaveURL(/\/settings\/notifications$/);

  await viewer.goto(link.pathname);
  await expect(viewer.getByRole("heading", { name: "This invite link has expired" })).toBeVisible();

  await owner.goto("/settings/members");
  const row = owner.getByRole("listitem").filter({ hasText: "Nasrin" });
  await expect(row.getByText("View only").first()).toBeVisible();
  await expect(row.getByText("Invited")).toHaveCount(0);
});

test("S5 — the owner records the hire and closes politely with everyone else", async () => {
  const owner = shared.owner as Page;
  await owner.goto(`/hires/${shared.hireId}/candidates`);
  await owner.getByRole("link", { name: /Sara/ }).first().click();
  const hire = owner.getByRole("button", { name: "Hire", exact: true });
  await hire.click();
  const confirmation = owner.locator("dialog").filter({ hasText: "Yes, hire" });
  const note = confirmation.getByRole("textbox");
  const start = confirmation.getByRole("combobox");
  await note.fill("Confirm availability");
  await start.press("ArrowDown");
  await confirmation.getByRole("button", { name: "Next month" }).press("Escape");
  await expect(start).toHaveAttribute("aria-expanded", "false");
  await expect(start).toBeFocused();
  await expect(note).toHaveValue("Confirm availability");
  await owner.keyboard.press("Escape");
  await expect(confirmation).toHaveCount(0);
  await expect(hire).toBeFocused();
  await hire.click();
  await expect(note).toHaveValue("");
  await owner.getByRole("button", { name: "Yes, hire" }).click();
  await expect(owner.getByText(/Congratulations! .* is hired/)).toBeVisible();

  await owner.goto(`/hires/${shared.hireId}/shortlist`);
  await owner.getByRole("button", { name: "Review and send" }).click();
  await owner.getByRole("button", { name: /Send to/ }).click();
  await expect(owner.getByText(/people informed/)).toBeVisible();

  await owner.goto(`/hires/${shared.hireId}`);
  await expect(owner.getByText(/^(Closed|Completed)$/).first()).toBeVisible();
  await owner.goto("/activity");
  await expect(owner.getByText(/hired/i).first()).toBeVisible();
  await expect(owner.getByRole("main").getByText(PERSIAN)).toHaveCount(0);
  await accessible(owner);

  const candidate = shared.candidate as Page;
  await candidate.goto(`/c/${shared.candidateToken}`);
  await expect(candidate.getByText(/hired/i).first()).toBeVisible();
});

test("insights — the owner sees how hiring went across roles", async () => {
  const owner = shared.owner as Page;
  await owner.goto("/insights");
  await expect(owner.getByRole("heading", { name: "Insights", level: 1 })).toBeVisible();
  const funnel = owner.getByRole("list", { name: "From application to hire" });
  await expect(funnel.getByRole("listitem")).toHaveCount(5);
  await expect(funnel.getByRole("listitem").filter({ hasText: "Hired" })).toContainText("1");
  await expect(owner.getByRole("columnheader", { name: "Channel" })).toBeVisible();
  await expect(owner.getByRole("img", { name: "Candidate quality" })).toBeVisible();
  const chart = owner.getByRole("list", { name: "Applications over time" });
  await expect(chart.getByRole("button")).toHaveCount(13);
  await chart.getByRole("button").last().focus();
  await expect(owner.getByRole("status")).toContainText(/applications? · \d+ finished/);
  await owner.getByRole("link", { name: "30 days" }).click();
  await expect(owner).toHaveURL(/\/insights\?days=30$/);
  await expect(chart.getByRole("button")).toHaveCount(30);
  await accessible(owner);

  await owner.goto("/");
  await expect(owner.getByRole("heading", { name: "Hi Mr Rezaei", level: 1 })).toBeVisible();
  await expect(owner.getByText("No open hires right now")).toBeVisible();
  const glance = owner.getByRole("heading", { name: "Last 30 days" });
  await expect(glance).toBeVisible();
  await owner.getByRole("link", { name: "See insights" }).click();
  await expect(owner).toHaveURL(/\/insights$/);
  await owner.goto("/hires?show=closed");
  await expect(owner.getByRole("link", { name: /Barista/ }).first()).toBeVisible();

  await owner.goto(`/hires/${shared.hireId}/shortlist`);
  await owner.getByRole("link", { name: /Compare the top \d/ }).click();
  await expect(owner).toHaveURL(/\/compare\?c=cand_/);
  const table = owner.getByRole("table");
  await expect(table.getByRole("columnheader", { name: /Sara/ })).toBeVisible();
  expect(await table.getByRole("columnheader").count()).toBeGreaterThanOrEqual(3);
  expect(await table.getByRole("rowheader").count()).toBeGreaterThanOrEqual(3);
  await expect(table.getByText("Meets").first()).toBeVisible();
  await accessible(owner);
});

test("a turned-down candidate joins the talent pool on their own terms", async ({ browser }) => {
  const declined = await newPage(browser);
  await declined.goto(`/c/${shared.declinedToken}`);
  await expect(
    declined.getByRole("heading", { name: "Hear about future openings?" }),
  ).toBeVisible();
  await expect(declined.getByText("This is separate from your application.")).toBeVisible();
  await accessible(declined);
  await declined.getByRole("button", { name: "Yes, keep me in mind" }).click();
  await expect(declined.getByRole("heading", { name: "You're in the talent pool" })).toBeVisible();
  await expect(declined.getByRole("button", { name: "Leave the talent pool" })).toBeVisible();

  const owner = shared.owner as Page;
  await owner.goto("/settings/pool");
  const members = owner.getByRole("list", { name: "People in your pool" });
  await expect(members.getByText("Mina R.")).toBeVisible();
  await expect(members.getByText("Barista · Shiraz")).toBeVisible();
  await expect(members.getByText("Not invited yet")).toBeVisible();
  await accessible(owner);
});

test("settings — webhooks explain that they come with Plus", async () => {
  const owner = shared.owner as Page;
  await owner.goto("/settings");
  await owner
    .getByRole("navigation", { name: "Settings sections" })
    .getByRole("link", { name: "Webhooks" })
    .click();
  await expect(owner).toHaveURL(/\/settings\/webhooks$/);
  await expect(owner.getByRole("heading", { name: "Webhooks come with Niroo Plus" })).toBeVisible();
  await expect(owner.getByRole("button", { name: "Pay" })).toBeVisible();
  await accessible(owner);
});

test("no page in the journeys broke the Content-Security-Policy", () => {
  expect(violations).toEqual([]);
});
