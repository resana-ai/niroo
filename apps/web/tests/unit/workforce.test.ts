import { expect, it } from "vitest";
import { exactToman, plansHref, workforceQuery } from "@/lib/workforce";

it("keeps the final rial in large approved budgets and localizes it", () => {
  expect(exactToman(Number.MAX_SAFE_INTEGER, "en")).toBe("900,719,925,474,099.1 toman");
  expect(exactToman(123456789, "fa")).toBe("۱۲٬۳۴۵٬۶۷۸٫۹ تومان");
  expect(exactToman(10, "fa")).toBe("۱ تومان");
  expect(exactToman(-30, "en")).toBe("—");
});
it("keeps branch, date and shift in the paging link", () => {
  const filters = workforceQuery({ branch: " ونک ", shift: "night", as_of: "2026-12-21" });
  const url = new URL(plansHref(filters, 2), "http://localhost");
  expect(url.searchParams.get("branch")).toBe("ونک");
  expect(url.searchParams.get("as_of")).toBe("2026-12-21");
  expect(url.searchParams.get("shift")).toBe("night");
  expect(url.searchParams.get("page")).toBe("2");
});
it("ignores ambiguous, invalid or cross-view filters", () => {
  expect(
    workforceQuery({
      mode: "random",
      shift: "lunch",
      page: "1.5",
      as_of: "2026-02-30",
      hire_id: "../bad",
      branch: ["a", "b"],
    }),
  ).toEqual({ mode: "coverage", page: 1, shift: null, as_of: null, branch: null, hire_id: null });
  expect(workforceQuery({ mode: "history", as_of: "2026-02-01" }).as_of).toBeNull();
});
