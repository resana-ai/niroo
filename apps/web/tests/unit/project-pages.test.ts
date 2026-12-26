import { expect, it } from "vitest";
import { ApiError, toProblem, unwrap } from "@/lib/api/errors";
import { everyPage } from "@/lib/pages";

it("keeps the project order and the latest details when pages overlap", async () => {
  const cursors: Array<string | undefined> = [];
  const projects = await everyPage(async (cursor) => {
    cursors.push(cursor);
    if (!cursor) {
      return {
        items: [
          { id: "a", title: "Cashier · Tehran" },
          { id: "b", title: "Cashier · Shiraz" },
        ],
        next_cursor: "second",
      };
    }
    if (cursor === "second") return { items: [], next_cursor: "last" };
    return {
      items: [
        { id: "b", title: "Cashier · شیراز · کیمیا" },
        { id: "c", title: "Barista" },
      ],
      next_cursor: null,
    };
  });
  expect(cursors).toEqual([undefined, "second", "last"]);
  expect(projects).toEqual([
    { id: "a", title: "Cashier · Tehran" },
    { id: "b", title: "Cashier · شیراز · کیمیا" },
    { id: "c", title: "Barista" },
  ]);
});

it("stops a project cursor cycle without returning a partial selection", async () => {
  const cursors: Array<string | undefined> = [];
  const projects = everyPage(async (cursor) => {
    cursors.push(cursor);
    if (cursors.length > 3) throw new Error("unexpected fourth request");
    return { items: [{ id: "a" }], next_cursor: cursor === "second" ? "third" : "second" };
  });
  await expect(projects).rejects.toThrow("Repeated project cursor");
  expect(cursors).toEqual([undefined, "second", "third"]);
});

it("preserves the retry instruction when the next project page is limited", async () => {
  const projects = everyPage<{ id: string }>(async (cursor) => {
    if (!cursor) return { items: [{ id: "a" }], next_cursor: "second" };
    return unwrap<{ items: { id: string }[] }>({
      response: new Response(null, { status: 429 }),
      error: { code: "READ_LIMIT", retry_after: 32, detail: "Please retry" },
    });
  });
  await expect(projects).rejects.toBeInstanceOf(ApiError);
  await expect(projects).rejects.toMatchObject({ status: 429, code: "READ_LIMIT" });
  await expect(projects.catch(toProblem)).resolves.toMatchObject({ retry_after: 32 });
});
