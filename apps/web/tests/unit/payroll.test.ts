import { expect, it } from "vitest";
import { monthlyRial, payrollEstimate } from "@/lib/payroll";

it("preserves single-rial amounts across monthly and annual views", () => {
  const wage = "۱۲٬۳۴۵٬۶۷۸٫۹";
  const benefits = "٩٠٠٬٠٠٠";
  const monthly = payrollEstimate(wage, benefits, 3, false);
  expect(monthly).toEqual({ salary: 370370367, allowances: 27000000, total: 397370367, months: 1 });
  expect(payrollEstimate(wage, benefits, 3, true)?.total).toBe(397370367 * 12);
  expect(payrollEstimate(wage, benefits, 3, false)).toEqual(monthly);
  expect(payrollEstimate(wage, "0", 0, false)?.total).toBe(0);
});

it("rejects ambiguous separators, negative benefits and unsafe totals", () => {
  for (const amount of ["12,5", "۱۲٫۳۴", "10e6", "-2", ""]) expect(monthlyRial(amount)).toBeNull();
  expect(payrollEstimate("100", "-2", 3, true)).toBeNull();
  expect(payrollEstimate("0", "2", 3, true)).toBeNull();
  expect(payrollEstimate("999999999999", "999999999999", 50, true)).toBeNull();
});
