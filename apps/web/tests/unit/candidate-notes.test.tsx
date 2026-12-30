import { act } from "@testing-library/react";
import { hydrateRoot, type Root } from "react-dom/client";
import { renderToString } from "react-dom/server";
import { NextIntlClientProvider } from "next-intl";
import { afterEach, expect, it, vi } from "vitest";
import en from "@/i18n/messages/en.json";
import { CandidateNotes } from "@/components/candidate-notes";

vi.mock("@resana/ui/toast", () => ({ useToast: () => ({}) }));
vi.mock("@/lib/actions/owner", () => ({ addNote: vi.fn() }));
vi.mock("@/components/read-only", () => ({ Editable: () => null }));

afterEach(() => {
  vi.useRealTimers();
});

it("hydrates a recent note against the server clock even after a minute boundary", async () => {
  const now = new Date("2026-11-16T08:00:58Z");
  vi.useFakeTimers();
  vi.setSystemTime(now);
  const note = {
    id: "one",
    author_name: "Kim",
    body: "Confirm weekend availability",
    created_at: "2026-11-16T08:00:00Z",
  };
  const view = (
    <NextIntlClientProvider locale="en" messages={en} timeZone="UTC" now={now}>
      <CandidateNotes candidateId="candidate" notes={[note]} />
    </NextIntlClientProvider>
  );
  const host = document.createElement("div");
  host.innerHTML = renderToString(view);
  expect(host.textContent).toContain("58 seconds ago");
  vi.advanceTimersByTime(4000);
  const onRecoverableError = vi.fn();
  let root: Root | undefined;
  try {
    await act(async () => {
      root = hydrateRoot(host, view, { onRecoverableError });
    });
    expect(onRecoverableError).not.toHaveBeenCalled();
    expect(host.textContent).toContain("58 seconds ago");
    act(() => {
      vi.advanceTimersByTime(30000);
    });
    expect(host.textContent).toContain("minutes ago");
  } finally {
    act(() => root?.unmount());
  }
});
