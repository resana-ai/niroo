import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";

type Tree = { [key: string]: string | Tree };

function leaves(tree: Tree, prefix = ""): Map<string, string> {
  const out = new Map<string, string>();
  for (const [key, value] of Object.entries(tree)) {
    const dotted = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") out.set(dotted, value);
    else for (const [k, v] of leaves(value, dotted)) out.set(k, v);
  }
  return out;
}

function placeholders(text: string): string[] {
  return [...text.matchAll(/\{(\w+)(?:,|\})/g)].map((match) => match[1] ?? "").sort();
}

function sources(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const full = path.join(dir, name);
    if (statSync(full).isDirectory()) return sources(full);
    return /\.tsx?$/.test(name) ? [full] : [];
  });
}

const enLeaves = leaves(en as Tree);

describe("translations", () => {
  it("provides a Persian translation and the required variables for every English key", () => {
    const persian = leaves(fa as Tree);
    expect([...persian.keys()].sort()).toEqual([...enLeaves.keys()].sort());
    for (const [key, original] of enLeaves) {
      const text = persian.get(key) ?? "";
      expect(text.trim(), key).not.toBe("");
      expect(new Set(placeholders(text)), key).toEqual(new Set(placeholders(original)));
    }
  });

  it("have no empty strings", () => {
    const empty = [...enLeaves].filter(([, value]) => !value.trim()).map(([key]) => key);
    expect(empty).toEqual([]);
  });

  it("are written in English", () => {
    const persian = [...enLeaves]
      .filter(([, value]) => /[\u0600-\u06ff]/.test(value))
      .map(([key]) => key);
    expect(persian).toEqual([]);
  });

  it("use well-formed placeholders", () => {
    const broken = [...enLeaves].filter(
      ([, value]) => (value.match(/\{/g) ?? []).length !== (value.match(/\}/g) ?? []).length,
    );
    expect(broken.map(([key]) => key)).toEqual([]);
    expect(placeholders("Hello {name}, {count, plural, one {# day} other {# days}}")).toEqual([
      "count",
      "name",
    ]);
  });

  it("cover every literal key used in the source", () => {
    const missing: string[] = [];
    for (const file of sources(path.resolve(import.meta.dirname, "../../src"))) {
      const code = readFileSync(file, "utf8");
      const bindings = [
        ...code.matchAll(
          /const (\w+) = (?:await )?(?:useTranslations|getTranslations)\("([\w.]+)"\)/g,
        ),
      ].map((match) => ({ name: match[1] ?? "", namespace: match[2] ?? "", at: match.index ?? 0 }));
      for (const name of new Set(bindings.map((binding) => binding.name))) {
        for (const call of code.matchAll(new RegExp(`\\b${name}\\("([\\w.-]+)"`, "g"))) {
          const scope = bindings
            .filter((binding) => binding.name === name && binding.at < (call.index ?? 0))
            .at(-1);
          if (!scope) continue;
          const key = `${scope.namespace}.${call[1]}`;
          if (!enLeaves.has(key)) missing.push(`${path.basename(file)}: ${key}`);
        }
      }
    }
    expect(missing).toEqual([]);
  });
});
