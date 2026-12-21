import { copyFile, mkdir } from "node:fs/promises";
import path from "node:path";

const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const files = [
  [
    "@fontsource-variable/vazirmatn/files/vazirmatn-arabic-wght-normal.woff2",
    "vazirmatn-arabic.woff2",
  ],
  [
    "@fontsource-variable/vazirmatn/files/vazirmatn-latin-wght-normal.woff2",
    "vazirmatn-latin.woff2",
  ],
  ["@fontsource-variable/sora/files/sora-latin-wght-normal.woff2", "sora-latin.woff2"],
  ["@fontsource-variable/sora/files/sora-latin-ext-wght-normal.woff2", "sora-latin-ext.woff2"],
];
await mkdir(path.join(root, "src/fonts"), { recursive: true });
for (const [from, to] of files) {
  await copyFile(path.join(root, "node_modules", from), path.join(root, "src/fonts", to));
}
