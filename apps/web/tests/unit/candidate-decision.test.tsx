import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ComponentProps, ReactNode } from "react";
import { beforeEach, expect, it, vi } from "vitest";
import { CandidateDecision } from "@/components/candidate-decision";
import { MessageCandidate } from "@/components/message-candidate";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import { decide, messageCandidate, undoDecision } from "@/lib/actions/owner";

const show = vi.hoisted(() => vi.fn());
vi.mock("@resana/ui/toast", () => ({ useToast: () => ({ show }) }));
vi.mock("@/components/refine", () => ({ Refine: () => null }));
vi.mock("@/i18n/navigation", () => ({ Link: "a" }));
vi.mock("@/lib/actions/owner", () => ({
  decide: vi.fn(),
  messageCandidate: vi.fn(),
  undoDecision: vi.fn(),
}));

beforeEach(() => {
  vi.clearAllMocks();
});

const advance = {
  id: "dec_1",
  type: "advance",
  decided_by: "Sam",
  decided_at: "2026-08-10T08:00:00Z",
  undoable_until: "2026-08-10T08:10:00Z",
};

function view(children: ReactNode, locale = "en") {
  return (
    <NextIntlClientProvider
      locale={locale}
      messages={locale === "fa" ? fa : en}
      now={new Date("2026-08-10T08:05:00Z")}
      timeZone="UTC"
    >
      {children}
    </NextIntlClientProvider>
  );
}

function controls(
  overrides: Partial<ComponentProps<typeof CandidateDecision>> = {},
  locale = "en",
) {
  return view(
    <CandidateDecision
      candidateId="cand_1"
      hireId="hire_1"
      name="Sam"
      status="shortlisted"
      decision={advance}
      closed={false}
      booked={false}
      {...overrides}
    />,
    locale,
  );
}

it.each(["en", "fa"])("Escape closes the calendar before the hire dialog in %s", (locale) => {
  const messages = locale === "fa" ? fa : en;
  render(controls({ status: "interviewed", decision: null }, locale));
  fireEvent.click(screen.getByRole("button", { name: messages.candidate.decide.hire }));
  const dialog = screen.getByRole("dialog");
  const note = screen.getByRole("textbox");
  fireEvent.change(note, { target: { value: "Confirm start date" } });
  const date = screen.getByRole("combobox");
  fireEvent.keyDown(date, { key: "ArrowDown" });
  const next = screen.getByRole("button", { name: messages.dateTime.next });
  next.focus();
  expect(fireEvent.keyDown(next, { key: "Escape" })).toBe(false);
  expect(screen.getByRole("dialog")).toBe(dialog);
  expect(date).toHaveAttribute("aria-expanded", "false");
  expect(date).toHaveFocus();
  expect(note).toHaveValue("Confirm start date");
  expect(fireEvent.keyDown(date, { key: "Escape" })).toBe(true);
  expect(decide).not.toHaveBeenCalled();
});

it("offers the author's active shortlist undo and respects interview progress", async () => {
  vi.mocked(undoDecision).mockResolvedValue({ ok: true, data: undefined });
  const { rerender } = render(controls());
  expect(screen.queryByRole("button", { name: "Hire" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Undo" }));
  await waitFor(() => expect(undoDecision).toHaveBeenCalledWith("dec_1", "cand_1"));
  rerender(controls({ booked: true, status: "interview_scheduled" }));
  expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
  expect(screen.getByRole("button", { name: "Hire" })).toBeInTheDocument();
  rerender(controls({ status: "screening", decision: null }));
  expect(screen.queryByRole("button")).toBeNull();
});

it("never offers a stale undo or offers to undo a final decision", () => {
  const { rerender } = render(controls({ decision: { ...advance, undoable_until: null } }));
  expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
  rerender(controls({ decision: { ...advance, undoable_until: advance.decided_at } }));
  expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
  const final = [
    ["hired", "hire"],
    ["rejected", "reject"],
  ] as const;
  for (const [status, type] of final) {
    rerender(controls({ closed: true, status, decision: { ...advance, type } }));
    expect(screen.getByText(/Sam/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Undo" })).toBeNull();
  }
});

it("does not carry a cancelled rejection note into an advance", async () => {
  vi.mocked(decide).mockResolvedValue({
    ok: true,
    data: { id: "dec_1", status: "shortlisted", next: null },
  });
  render(controls({ status: "screened", decision: null }));
  fireEvent.click(screen.getByRole("button", { name: "Not selected" }));
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "Check availability" } });
  fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
  fireEvent.click(screen.getByRole("button", { name: "Move to shortlist" }));
  expect(screen.getByRole("textbox")).toHaveValue("");
  fireEvent.click(screen.getByRole("button", { name: "Yes, add" }));
  await waitFor(() => expect(decide).toHaveBeenCalledWith("cand_1", "advance", "", undefined));
});

it.each(["en", "fa"])("retains skipped messages and confirms a queue in %s", async (locale) => {
  const t = (locale === "fa" ? fa : en).candidate.message;
  vi.mocked(messageCandidate)
    .mockResolvedValueOnce({ ok: true, data: { status: "skipped" } })
    .mockResolvedValueOnce({ ok: true, data: { status: "queued" } });
  render(view(<MessageCandidate candidateId="cand_1" disabled={false} />, locale));
  fireEvent.click(screen.getByRole("button", { name: t.open }));
  fireEvent.change(screen.getByRole("textbox"), { target: { value: "Thursday?" } });
  fireEvent.click(screen.getByRole("button", { name: t.send }));
  await waitFor(() => expect(show).toHaveBeenCalledWith(t.failed, { tone: "danger" }));
  expect(screen.getByRole("textbox")).toHaveValue("Thursday?");
  fireEvent.click(screen.getByRole("button", { name: t.send }));
  await waitFor(() => expect(show).toHaveBeenCalledWith(t.sent, { tone: "success" }));
  expect(screen.queryByRole("dialog")).toBeNull();
});
