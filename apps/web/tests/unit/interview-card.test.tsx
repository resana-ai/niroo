import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, expect, it, vi } from "vitest";
import { InterviewCard } from "@/components/interview-card";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import { rescheduleInterview } from "@/lib/actions/owner";
import type { Interview } from "@/lib/api/types";

const show = vi.hoisted(() => vi.fn());
vi.mock("@resana/ui/toast", () => ({ useToast: () => ({ show }) }));
vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
vi.mock("@/lib/actions/owner", () => ({
  interviewOutcome: vi.fn(),
  rescheduleInterview: vi.fn(),
}));

const interview: Interview = {
  id: "interview_1",
  hire_id: "hire_1",
  candidate_id: "candidate_1",
  display_name: "Mina",
  status: "confirmed",
  version: 3,
  starts_at: "2029-03-10T23:15:00Z",
  ends_at: "2029-03-10T23:45:00Z",
  kind: "phone",
  label: null,
  place: null,
  meeting_url: null,
  proposed_slots: [],
  reschedule_count: 0,
};

function card(locale: string, data = interview) {
  return (
    <NextIntlClientProvider locale={locale} messages={locale === "fa" ? fa : en} timeZone="UTC">
      <InterviewCard interview={data} now={Date.parse("2029-03-08T11:00:00Z")} />
    </NextIntlClientProvider>
  );
}

const button = (name: string) => screen.getByRole("button", { name });
const hour = (locale: string) => {
  const messages = locale === "fa" ? fa : en;
  return screen.getByRole("combobox", {
    name: `${messages.interviews.newTime}, ${messages.dateTime.hour}`,
  });
};

beforeEach(() => {
  vi.resetAllMocks();
});

it.each(["en", "fa"])("discards an abandoned move and blocks an unchanged time in %s", (locale) => {
  const t = (locale === "fa" ? fa : en).interviews;
  render(card(locale));
  fireEvent.click(button(t.move));
  expect(hour(locale)).toHaveValue("02");
  expect(button(t.moveAction)).toBeDisabled();
  fireEvent.change(hour(locale), { target: { value: "14" } });
  expect(button(t.moveAction)).toBeEnabled();
  fireEvent.click(button(t.keep));
  fireEvent.click(button(t.move));
  expect(hour(locale)).toHaveValue("02");
  fireEvent.click(button(t.moveAction));
  expect(rescheduleInterview).not.toHaveBeenCalled();
});

it("retains a failed edit and retries the Tehran minute on the intended day", async () => {
  const t = en.interviews;
  vi.mocked(rescheduleInterview)
    .mockResolvedValueOnce({ ok: false, problem: { detail: "Time unavailable" } })
    .mockResolvedValueOnce({ ok: true, data: undefined });
  render(card("en"));
  fireEvent.click(button(t.move));
  fireEvent.change(hour("en"), { target: { value: "14" } });
  fireEvent.click(button(t.moveAction));
  await waitFor(() => expect(show).toHaveBeenCalledWith("Time unavailable", { tone: "danger" }));
  expect(hour("en")).toHaveValue("14");
  await waitFor(() => expect(button(t.moveAction)).toBeEnabled());
  fireEvent.click(button(t.moveAction));
  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(rescheduleInterview).toHaveBeenCalledTimes(2);
  expect(rescheduleInterview).toHaveBeenLastCalledWith(
    interview.id,
    interview.version,
    { starts_at: "2029-03-11T14:45:00+03:30" },
    interview.hire_id,
  );
});

it.each(["move", "cancel"] as const)("never rebases a pending %s on a newer version", (action) => {
  const t = en.interviews;
  const { rerender } = render(card("en"));
  fireEvent.click(button(t[action]));
  if (action === "move") fireEvent.change(hour("en"), { target: { value: "14" } });
  const changed = {
    ...interview,
    version: 4,
    starts_at: "2029-03-11T08:30:00Z",
    ends_at: "2029-03-11T09:00:00Z",
  };
  rerender(card("en", changed));
  expect(screen.getByRole("alert")).toHaveTextContent(t.stale);
  const submit = button(action === "move" ? t.moveAction : t.cancelAction);
  expect(submit).toBeDisabled();
  fireEvent.click(submit);
  expect(rescheduleInterview).not.toHaveBeenCalled();
  fireEvent.click(button(t.keep));
  fireEvent.click(button(t.move));
  expect(hour("en")).toHaveValue("12");
  expect(button(t.moveAction)).toBeDisabled();
});
