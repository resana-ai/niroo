import { expect, it } from "vitest";
import { projectPlan, prioritize, summary } from "@/lib/work-plan";

const now = Date.parse("2026-12-01T10:00:00Z");
const active = {
  id: "hire/1",
  state: "intake" as const,
  role_title: "نام خصوصی",
  headcount: 2,
  hired_count: 1,
  counts: { pending_approvals: 0, candidates: 3 },
  expires_at: null,
  always_on: false,
};

it("links to each project's correct step and excludes closed projects", () => {
  const rows = projectPlan(
    [active, { ...active, state: "completed" }, { ...active, state: "interviewing" }],
    now,
  );
  expect(rows.map((row) => row.href)).toEqual(["/hires/hire%2F1", "/hires/hire%2F1/interviews"]);
  expect(rows[0]?.detail[0]).toBe("1 open · 3 applicants");
});

it("prioritizes pending approvals then expiring roles, including the 72-hour boundary", () => {
  const expiring = { ...active, expires_at: "2026-12-04T10:00:00Z" };
  const rows = prioritize(
    projectPlan(
      [
        { ...expiring, always_on: true },
        expiring,
        { ...active, counts: { ...active.counts, pending_approvals: 1 } },
        { ...active, state: "shortlist_ready" },
      ],
      now,
    ),
  );
  expect(rows.map((row) => row.urgent)).toEqual([true, true, true, false]);
  expect(rows[0]?.href).toBe("/approvals");
  expect(rows[1]?.action[0]).toBe("Check expiry");
  expect(rows[2]?.href).toContain("/shortlist");
});

it("shares only aggregate action counts, in both languages", () => {
  const rows = projectPlan([active, active], now);
  for (const fa of [false, true]) {
    const output = summary(rows, fa);
    expect(output.split("\n")).toHaveLength(1);
    expect(output).toBe(rows[0]?.action[fa ? 1 : 0] + " · " + (fa ? "۲" : "2"));
    expect(output).not.toContain("نام خصوصی");
    expect(output).not.toContain(rows[0]?.id);
  }
});
