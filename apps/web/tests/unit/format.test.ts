import {
  formatDate,
  formatHours,
  formatSchedule,
  formatPercent,
  formatRange,
  formatTime,
  formatToman,
  initials,
  relativeTime,
  toLatinDigits,
} from "@/lib/format";

describe("formatting", () => {
  it("uses Persian digits, calendar and pay units only in Persian", () => {
    expect(formatDate("2026-03-21T10:00:00Z", "fa", true)).toContain("۱۴۰۵");
    expect(formatDate("2026-03-21T10:00:00Z", "en", true)).toContain("2026");
    expect(formatToman(150_000_000, "fa")).toBe("۱۵ میلیون تومان");
    expect(formatRange(5_000_000, 150_000_000, "fa")).toBe("۵۰۰٬۰۰۰ تومان تا ۱۵ میلیون تومان");
  });

  it("shows rial amounts as toman", () => {
    expect(formatToman(150_000_000, "en")).toBe("15M toman");
    expect(formatToman(125_000_000, "en")).toBe("12.5M toman");
    expect(formatToman(5_000_000, "en")).toBe("500,000 toman");
    expect(formatToman(null, "en")).toBe("—");
  });

  it("renders the start before the end in Persian and retains the original English hours", () => {
    const schedule = {
      days: [0, 1, 2],
      start: "09:00",
      end: "17:00",
      shift: null,
      employment_type: "full_time",
      label: "Saturday to Monday, 09:00–17:00, full-time",
    };
    expect(formatSchedule(schedule, "en")).toBe(schedule.label);
    expect(formatSchedule(schedule, "fa")).toBe("شنبه تا دوشنبه، ۰۹:۰۰ تا ۱۷:۰۰، تمام‌وقت");
    expect(formatSchedule({ ...schedule, days: [5, 1], start: "22:00", end: "06:00" }, "fa")).toBe(
      "یکشنبه و پنجشنبه، ۲۲:۰۰ تا ۰۶:۰۰، تمام‌وقت",
    );
    expect(
      formatSchedule({ ...schedule, days: [], start: null, end: null, shift: "night" }, "fa"),
    ).toBe("شیفت شب، تمام‌وقت");
    expect(formatHours("9:15", "12:45", "fa")).toBe("۹:۱۵ تا ۱۲:۴۵");
    expect(formatHours("9:15", "12:45", "en")).toBe("9:15–12:45");
  });

  it("joins salary ranges", () => {
    expect(formatRange(120_000_000, 150_000_000, "en")).toBe("12–15M toman");
    expect(formatRange(5_000_000, 150_000_000, "en")).toBe("500,000 toman – 15M toman");
    expect(formatRange(150_000_000, 150_000_000, "en")).toBe("15M toman");
    expect(formatRange(null, null, "en")).toBe("—");
  });

  it("formats percentages", () => {
    expect(formatPercent(42, "en")).toBe("42%");
  });

  it("shows dates and times in Tehran on the Gregorian calendar", () => {
    const moment = new Date(Date.UTC(2026, 9, 10, 13, 0));
    expect(formatDate(moment, "en")).toBe("Saturday, 10 October");
    expect(formatDate(moment, "en", true)).toBe("Saturday, 10 October 2026");
    expect(formatTime(moment, "en")).toBe("16:30");
  });

  it("reads Persian and Arabic digits typed by people", () => {
    expect(toLatinDigits("۰۹۱۲٣٤")).toBe("091234");
  });

  it("builds initials and relative times", () => {
    expect(initials("Sara Ahmadi Rad")).toBe("SA");
    expect(relativeTime(new Date(Date.UTC(2026, 0, 1, 10)), "en", Date.UTC(2026, 0, 1, 12))).toBe(
      "2 hours ago",
    );
  });
});
