/** Retrieve every open project for the shared dashboard selectors and action plan. */
export async function everyPage<T extends { id: string }>(
  load: (cursor: string | undefined) => Promise<{ items: T[]; next_cursor?: string | null }>,
): Promise<T[]> {
  const rows = new Map<string, T>();
  const seen = new Set<string>();
  let cursor: string | undefined;
  do {
    const page = await load(cursor);
    for (const row of page.items) rows.set(row.id, row);
    cursor = page.next_cursor ?? undefined;
    if (cursor && seen.has(cursor)) throw new Error("Repeated project cursor");
    if (cursor) seen.add(cursor);
  } while (cursor);
  return Array.from(rows.values());
}
