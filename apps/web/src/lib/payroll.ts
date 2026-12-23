/** Inputs are monthly toman. Keep whole rial amounts until formatting for display. */
export function monthlyRial(value: string): number | null {
  const raw = value
    .trim()
    .replace(/[٠-٩۰-۹]/g, (digit) => String(digit.charCodeAt(0) & 15))
    .replace(/٬/g, ",")
    .replace(/٫/g, ".");
  if (!/^(?:\d{1,12}|\d{1,3}(?:,\d{3}){1,3})(?:\.\d)?$/.test(raw)) return null;
  const [whole, tenth = "0"] = raw.replaceAll(",", "").split(".");
  return Number(whole) * 10 + Number(tenth);
}

export function payrollEstimate(wage: string, benefits: string, seats: number, annual: boolean) {
  const pay = monthlyRial(wage);
  const extra = monthlyRial(benefits);
  if (!pay || extra === null || !Number.isSafeInteger(seats) || seats < 0) return null;
  const months = annual ? 12 : 1;
  const salary = pay * seats * months;
  const allowances = extra * seats * months;
  const total = salary + allowances;
  if (!Number.isSafeInteger(total)) return null;
  return { salary, allowances, total, months };
}
