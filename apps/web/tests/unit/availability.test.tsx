import { ToastProvider } from "@resana/ui/toast";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, expect, it, vi } from "vitest";
import { DateField, TimeField } from "@/components/date-time";
import { AvailabilityForm } from "@/components/settings/availability-form";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import type { components } from "@/lib/api/schema";

const { readAvailability, saveAvailability } = vi.hoisted(() => ({
  readAvailability: vi.fn(),
  saveAvailability: vi.fn(),
}));
vi.mock("@/lib/actions/settings", () => ({ readAvailability, saveAvailability }));

const initial: components["schemas"]["AvailabilityOut"] = {
  weekly_slots: [{ weekday: 0, start: "10:00", end: "12:00" }],
  exceptions: ["2026-03-21"],
  confirmed: true,
  version: 3,
  session_minutes: 30,
  gap_minutes: 10,
  summary: "Saturday 10:00–12:00",
  timezone: "Asia/Tehran",
};
const offer = {
  ...initial,
  confirmed: false,
  weekly_slots: [{ weekday: 1, start: "09:00", end: "17:00" }],
  summary: "Sunday 09:00–17:00",
};

function availability(locale: "en" | "fa" = "en") {
  render(
    <NextIntlClientProvider locale={locale} messages={locale === "en" ? en : fa}>
      <ToastProvider>
        <AvailabilityForm initial={initial} />
      </ToastProvider>
    </NextIntlClientProvider>,
  );
}
beforeEach(() => {
  vi.resetAllMocks();
  readAvailability.mockResolvedValue({ ok: true, data: offer });
  saveAvailability.mockResolvedValue({ ok: true, data: { ...offer, confirmed: true, version: 4 } });
});

it("discards a stale reading and saves only the hours the owner confirmed", async () => {
  availability();
  const t = en.settings.availability;
  const input = screen.getByPlaceholderText(t.sayPlaceholder);
  const preview = screen.getByRole("button", { name: t.understand });
  fireEvent.change(input, { target: { value: "Sunday 9 to 5" } });
  fireEvent.click(preview);
  await waitFor(() => expect(screen.getByRole("button", { name: t.confirm })).toBeEnabled());
  fireEvent.change(input, { target: { value: "Sunday 09:00 to 17:00" } });
  expect(screen.queryByRole("button", { name: t.confirm })).toBeNull();
  expect(saveAvailability).not.toHaveBeenCalled();
  fireEvent.click(preview);
  await waitFor(() => expect(screen.getByRole("button", { name: t.confirm })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: t.confirm }));
  await waitFor(() => expect(saveAvailability).toHaveBeenCalledOnce());
  expect(readAvailability).toHaveBeenCalledTimes(2);
  expect(saveAvailability).toHaveBeenCalledWith({
    weekly_slots: offer.weekly_slots,
    exceptions: offer.exceptions,
    session_minutes: 30,
    gap_minutes: 10,
    expected_version: 3,
  });
  await waitFor(() => expect(screen.getByRole("combobox", { name: t.day })).toHaveValue("1"));
});

it("renders the Persian weekly summary, saved exceptions and controls in the correct order", () => {
  availability("fa");
  expect(screen.getByText(/شنبه ۱۰:۰۰ تا ۱۲:۰۰/)).toBeVisible();
  expect(screen.queryByText(/Saturday/)).toBeNull();
  expect(screen.getAllByText(/فروردین/).length).toBeGreaterThan(0);
});

it("uses the Persian calendar for display and submits ISO dates, including at Nowruz", () => {
  const onChange = vi.fn();
  render(
    <NextIntlClientProvider locale="fa" messages={fa}>
      <DateField value="2026-03-21" min="2026-03-21" onChange={onChange} />
    </NextIntlClientProvider>,
  );
  const input = screen.getByRole("combobox");
  fireEvent.keyDown(input, { key: "ArrowDown" });
  const calendar = within(screen.getByRole("dialog"));
  expect(calendar.getByText(/فروردین ۱۴۰۵/)).toBeVisible();
  fireEvent.click(calendar.getByRole("button", { name: fa.dateTime.previous }));
  expect(calendar.getByText(/اسفند ۱۴۰۴/)).toBeVisible();
  expect(calendar.getByText("۲۹")).toBeDisabled();
  fireEvent.click(calendar.getByRole("button", { name: fa.dateTime.next }));
  fireEvent.click(calendar.getByText("۲"));
  expect(onChange).toHaveBeenCalledWith("2026-03-22");
  expect(input).toHaveFocus();
});

it("retains Gregorian leap days in English and respects the earliest date", () => {
  const onChange = vi.fn();
  render(
    <NextIntlClientProvider locale="en" messages={en}>
      <DateField value="2028-02-01" min="2028-02-02" onChange={onChange} />
    </NextIntlClientProvider>,
  );
  fireEvent.click(screen.getByRole("combobox"));
  expect(screen.getByText("1")).toBeDisabled();
  fireEvent.click(screen.getByText("29"));
  expect(onChange).toHaveBeenCalledWith("2028-02-29");
});

it("keeps the hour before the minute inside a right-to-left page", () => {
  const onChange = vi.fn();
  render(
    <NextIntlClientProvider locale="fa" messages={fa}>
      <div dir="rtl">
        <TimeField aria-label="از" value="09:15" onChange={onChange} />
      </div>
    </NextIntlClientProvider>,
  );
  const hour = screen.getByRole("combobox", { name: /از.*ساعت/ });
  expect(hour.closest("[dir]")).toHaveAttribute("dir", "ltr");
  expect(within(hour).getByRole("option", { name: "۰۹" })).toBeVisible();
  fireEvent.change(hour, { target: { value: "12" } });
  expect(onChange).toHaveBeenCalledWith("12:15");
});
it("does not silently retry a stale review or erase the proposal", async () => {
  saveAvailability.mockResolvedValue({ ok: false, problem: { status: 412 } });
  availability();
  const t = en.settings.availability;
  fireEvent.change(screen.getByPlaceholderText(t.sayPlaceholder), {
    target: { value: "Sunday 9 to 5" },
  });
  fireEvent.click(screen.getByRole("button", { name: t.understand }));
  await waitFor(() => expect(screen.getByRole("button", { name: t.confirm })).toBeEnabled());
  fireEvent.click(screen.getByRole("button", { name: t.confirm }));
  await screen.findByText(t.stale);
  expect(screen.getByRole("button", { name: t.confirm })).toBeDisabled();
  expect(screen.getByRole("button", { name: t.reload })).toBeEnabled();
  expect(screen.getByText(/Sunday 09:00–17:00/)).toBeVisible();
  expect(saveAvailability).toHaveBeenCalledOnce();
});
