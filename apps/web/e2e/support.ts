import { createHash, createHmac, randomInt } from "node:crypto";
import AxeBuilder from "@axe-core/playwright";
import { type APIRequestContext, expect, type Page } from "@playwright/test";

export const FINISHED = /Your answers have (?:reached|been recorded)/;
export const ASKS_NAME = /\bname\b/i;
export const PERSIAN = /[\u0600-\u06ff]/;
export const API = process.env.E2E_API_URL ?? "http://localhost:8080/api";

export function phone(): string {
  return `0912${String(randomInt(0, 10_000_000)).padStart(7, "0")}`;
}

function zeroBits(digest: Buffer): number {
  let bits = 0;
  for (const byte of digest) {
    if (byte === 0) {
      bits += 8;
      continue;
    }
    return bits + Math.clz32(byte) - 24;
  }
  return bits;
}

export async function proof(
  request: APIRequestContext,
): Promise<{ challenge: string; nonce: string }> {
  const issued = (await (await request.get(`${API}/v1/public/captcha`)).json()) as {
    challenge: string;
    difficulty: number;
  };
  for (let nonce = 0; ; nonce += 1) {
    if (
      zeroBits(createHash("sha256").update(`${issued.challenge}:${nonce}`).digest()) >=
      issued.difficulty
    ) {
      return { challenge: issued.challenge, nonce: String(nonce) };
    }
  }
}

export async function accessible(page: Page, exclude: string[] = []) {
  const builder = new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]);
  for (const selector of exclude) builder.exclude(selector);
  const result = await builder.analyze();
  const serious = result.violations.filter(
    (violation) => violation.impact === "serious" || violation.impact === "critical",
  );
  expect(
    serious.map(
      (violation) =>
        `${violation.id}: ${violation.nodes
          .map(
            (node) =>
              `${node.target.join(" ")} (${node.failureSummary?.replace(/\s+/g, " ").trim() ?? ""})`,
          )
          .join(", ")}`,
    ),
  ).toEqual([]);
}

export async function signIn(page: Page, number: string, name: string) {
  await page.goto("/auth/login");
  await completeSignIn(page, number, name);
}

export async function completeSignIn(page: Page, number: string, name: string) {
  await page.getByLabel("Mobile number").fill(number);
  await page.getByRole("button", { name: "Send code" }).click();
  const code = await page.locator("b.latin").first().textContent();
  expect(code).toMatch(/^\d{6}$/);
  await page.getByLabel("Verification code").fill(code ?? "");
  await page.getByLabel("Your name (optional)").fill(name);
  await page.getByRole("button", { name: "Sign in", exact: true }).click();
}

export function answerFor(question: string, strong: boolean): string {
  if (/pay|toman/i.test(question)) return strong ? "16 million toman" : "40 million toman";
  if (/years|experience/i.test(question)) return strong ? "3 years" : "none";
  if (/get to|how long/i.test(question)) return "Under 15 minutes";
  if (/start/i.test(question)) return "This week";
  return strong ? "Yes" : "No";
}

export function ownerAnswer(question: string): string {
  if (/pay|salary|toman/i.test(question)) return "15 to 18 million toman, with insurance";
  if (/experience/i.test(question)) return "At least 2 years";
  if (/\bdays\b|\btime\b|hours/i.test(question)) return "Saturday to Wednesday, 4 to 10 pm";
  if (/neighbou?rhood|street|where/i.test(question)) return "Zand Street";
  if (/start/i.test(question)) return "From next week";
  return "Yes";
}

export async function screenByApi(
  request: APIRequestContext,
  code: string,
  name: string,
  strong: boolean,
) {
  let applied = await request.post(`${API}/v1/public/apply/${code}`, {
    data: { name, phone: phone(), captcha: await proof(request) },
  });
  for (let attempt = 0; attempt < 3 && applied.status() === 429; attempt += 1) {
    const wait = Number(applied.headers()["retry-after"] ?? "5");
    await new Promise((resolve) => setTimeout(resolve, (wait + 1) * 1000));
    applied = await request.post(`${API}/v1/public/apply/${code}`, {
      data: { name, phone: phone(), captcha: await proof(request) },
    });
  }
  expect(applied.status(), await applied.text()).toBe(201);
  const { candidate_token: token } = (await applied.json()) as { candidate_token: string };
  const say = async (text: string, action?: string) => {
    const response = await request.post(`${API}/v1/public/candidates/${token}/messages`, {
      data: { text, action: action ?? null },
    });
    expect(response.status(), await response.text()).toBe(202);
    return (
      (await response.json()) as {
        messages: { text: string; buttons: { text: string; data?: string }[][] }[];
      }
    ).messages;
  };
  let messages = await say("", "start");
  messages = await say("I agree", "consent:yes");
  for (let turn = 0; turn < 12; turn += 1) {
    const last = messages.at(-1);
    if (!last || messages.some((message) => FINISHED.test(message.text))) break;
    if (ASKS_NAME.test(last.text) && !last.buttons.flat().length) {
      messages = await say(name);
      continue;
    }
    const options = last.buttons.flat().filter((button) => button.data?.startsWith("ans:"));
    if (options.length) {
      const choice = strong ? options[0] : options.at(-1);
      messages = await say(choice?.text ?? "", choice?.data);
      continue;
    }
    messages = await say(answerFor(last.text, strong));
  }
  return token;
}

export async function lastFrom(page: Page, from: "niroo" | "owner" | "user"): Promise<string> {
  return (await page.locator(`[data-from="${from}"]`).last().innerText()).trim();
}

export const MINI_APP_TOKEN = process.env.NIROO_MINI_APP_TOKEN ?? "";

export function miniLaunch(userId: number, token = MINI_APP_TOKEN): string {
  const fields: Record<string, string> = {
    auth_date: String(Math.floor(Date.now() / 1000)),
    query_id: "AAE2E",
    user: JSON.stringify({ id: userId, first_name: "Reza" }),
  };
  const check = Object.keys(fields)
    .sort()
    .map((key) => `${key}=${fields[key]}`)
    .join("\n");
  const secret = createHmac("sha256", "WebAppData").update(token).digest();
  const hash = createHmac("sha256", secret).update(check).digest("hex");
  return new URLSearchParams({ ...fields, hash }).toString();
}

export function miniUrl(userId: number, to: string, token = MINI_APP_TOKEN): string {
  const launch = new URLSearchParams({
    tgWebAppData: miniLaunch(userId, token),
    tgWebAppVersion: "8.0",
    tgWebAppPlatform: "android",
  });
  return `/mini?${new URLSearchParams({ to }).toString()}#${launch.toString()}`;
}
