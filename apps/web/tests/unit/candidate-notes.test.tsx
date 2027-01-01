import { act, fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { expect, it, vi } from "vitest";
import { CandidateNotes } from "@/components/candidate-notes";
import en from "@/i18n/messages/en.json";
import { addNote } from "@/lib/actions/owner";
import type { Result } from "@/lib/actions/result";

const show = vi.hoisted(() => vi.fn());
vi.mock("@resana/ui/toast", () => ({ useToast: () => ({ show }) }));
vi.mock("@/lib/actions/owner", () => ({ addNote: vi.fn() }));

it.each(["next", "cleared", "saved", "failed"])("keeps the draft on %s", async (caseName) => {
  vi.clearAllMocks();
  let finish!: (result: Result) => void;
  const response = new Promise<Result>((resolve) => {
    finish = resolve;
  });
  vi.mocked(addNote).mockReturnValueOnce(response);
  render(
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
      <CandidateNotes candidateId="cand_1" notes={[]} />
    </NextIntlClientProvider>,
  );
  const field = screen.getByRole("textbox", { name: en.candidate.notes.label });
  const submit = screen.getByRole("button", { name: en.candidate.notes.add });
  fireEvent.change(field, { target: { value: "  Discuss availability  " } });
  fireEvent.click(submit);
  expect(addNote).toHaveBeenCalledWith("cand_1", "Discuss availability");
  if (caseName === "next" || caseName === "cleared") {
    fireEvent.change(field, { target: { value: caseName === "next" ? "Check references" : "" } });
  }
  await act(async () => {
    finish(
      caseName === "failed"
        ? { ok: false, problem: { detail: "Unavailable" } }
        : { ok: true, data: undefined },
    );
  });
  if (caseName === "failed") {
    expect(show).toHaveBeenCalledWith("Unavailable", { tone: "danger" });
    expect(field).toHaveValue("  Discuss availability  ");
  } else expect(field).toHaveValue(caseName === "next" ? "Check references" : "");
  expect(addNote).toHaveBeenCalledTimes(1);
});
