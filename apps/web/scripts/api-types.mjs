import { readFile, writeFile } from "node:fs/promises";
import path from "node:path";
import openapiTS, { astToString } from "openapi-typescript";
import ts from "typescript";

const root = path.dirname(new URL(import.meta.url).pathname);
const input = path.resolve(root, "../../api/openapi.json");
const output = path.resolve(root, "../src/lib/api/schema.d.ts");

const spec = JSON.parse(await readFile(input, "utf8"));
const generated = astToString(await openapiTS(spec));
const source = ts.createSourceFile("schema.d.ts", generated, ts.ScriptTarget.Latest, true);
const printer = ts.createPrinter({ removeComments: true, newLine: ts.NewLineKind.LineFeed });
await writeFile(output, printer.printFile(source));
