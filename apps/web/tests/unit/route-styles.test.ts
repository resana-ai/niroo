// @vitest-environment node
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import tailwind from "@tailwindcss/postcss";
import { expect, it } from "vitest";

const resolve = createRequire(import.meta.url).resolve;
const src = path.resolve(import.meta.dirname, "../../src");
const source = (file: string) => readFileSync(path.resolve(src, file), "utf8");
const ui = (file: string) => readFileSync(resolve("@resana/ui/" + file), "utf8");

it("ships the assistant with the workspace while keeping public forms and artwork styled", () => {
  const base = ui("styles.css");
  expect(base).not.toMatch(/\.rai-|@keyframes rai-/);
  expect(base).toContain('[data-slot="field"]');
  expect(base).toContain(".device-art");
  expect(base).toContain(".btn-primary");
  const global = source("styles/globals.css");
  expect(global).toContain('@import "@resana/ui/styles.css"');
  expect(global).not.toContain("assistant.css");
  expect(source("app/[locale]/layout.tsx")).not.toContain("assistant.css");
  const workspace = source("app/[locale]/(app)/layout.tsx");
  expect(workspace).toMatch(/@resana\/ui\/assistant\.css[\s\S]*@\/styles\/workspace\.css/);
  const assistant = ui("assistant.css");
  for (const rule of [
    ".rai-dock",
    ".rai-chip:focus-visible",
    ".rai-composer",
    ".rai-insight",
    ".rai-map",
    "@keyframes rai-bounce",
    "prefers-reduced-motion",
    "forced-colors",
  ]) {
    expect(assistant).toContain(rule);
  }
});

it("keeps only the active Latin face and preloads the Persian face on Persian pages", () => {
  const layout = source("app/[locale]/layout.tsx");
  expect(layout.match(/localFont\(/g)).toHaveLength(1);
  expect(layout).toContain('src: "../../fonts/sora-latin.woff2"');
  expect(layout).toContain("preload: true");
  expect(layout).toMatch(/locale === "fa" && \(\s*<link[^>]+href="\/fonts\/Estedad.woff2"/);
  const global = source("styles/globals.css");
  expect(global).toContain("--font-sans: Estedad, var(--font-sora");
  expect(global).toContain("--font-latin: var(--font-sans)");
  expect(global).not.toContain("--font-vazirmatn");
});

// Use the same PostCSS instance as the installed Tailwind plugin, including under pnpm.
const postcss = createRequire(resolve("@tailwindcss/postcss"))("postcss") as (
  plugins: ReturnType<typeof tailwind>[],
) => {
  process(css: string, options: { from: string }): Promise<{ css: string }>;
};

async function compile(file: string) {
  const from = path.join(src, "styles", file);
  const build = postcss([tailwind({ optimize: false })]);
  return (await build.process(readFileSync(from, "utf8"), { from })).css;
}

it("compiles header, footer and error styles without the job form or workspace grid", async () => {
  const home = await compile("globals.css");
  expect(home).toContain(".min-h-dvh");
  expect(home).toContain(".min-h-\\[70dvh\\]");
  expect(home).toContain(".max-w-6xl");
  expect(home).toContain(".rounded-control");
  expect(home).toContain(".min-w-11");
  expect(home).toContain(".bg-flow");
  expect(home).toContain(".bottom-20");
  expect(home).not.toContain(".rounded-card");
  expect(home).not.toContain(".sm\\:grid-cols-\\[1fr_1fr_auto\\]");
  expect(home).not.toContain("14rem minmax");
  const views = await compile("views.css");
  expect(views).toContain(".rounded-card");
  expect(views).toContain(".shadow-soft");
  expect(views).toContain(".sm\\:grid-cols-\\[1fr_1fr_auto\\]");
  expect(views).toMatch(/14rem minmax\(0,\s*1fr\)/);
  expect(views).toContain(".dark\\:text-violet");
  expect(views).toContain(".safe-bottom");
});

it("attaches the full utility sheet to every non-landing page without loading it at home", () => {
  const sheet = 'import "@/styles/views.css"';
  const routes = "app/[locale]";
  expect(source("components/public-frame.tsx")).toContain(sheet);
  expect(source(routes + "/layout.tsx")).not.toContain(sheet);
  expect(source(routes + "/page.tsx")).not.toContain(sheet);
  const entries = readdirSync(path.join(src, routes), { recursive: true, encoding: "utf8" });
  for (const entry of entries) {
    if (path.basename(entry) !== "page.tsx" || entry === "page.tsx") continue;
    const page = source(path.join(routes, entry));
    if (page.includes('from "@/components/public-frame"')) continue;
    const layout = path.join(routes, entry.split(path.sep)[0]!, "layout.tsx");
    const shell = existsSync(path.join(src, layout)) ? source(layout) : "";
    expect(page + shell, entry).toContain(sheet);
  }
});
