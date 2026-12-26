import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { KadrExport } from "@/components/kadr-export";
import { createKadr, previewKadr } from "@/lib/actions/owner";

vi.mock("@/lib/actions/owner", () => ({
  createKadr: vi.fn(),
  previewKadr: vi.fn(),
}));
const draft = {
  city: "Tehran",
  title: "Barista",
  employment_type: "part_time" as const,
  hire_id: "hire_06H5K1P585V259SWNFDK6AWE3R",
  headcount: 2,
  show_salary: false,
  org_id: "org_06H5K1P585V259SWNFDK6AWE3R",
  version: 4,
};
const job = "job_06H5K1P585V259SWNFDK6AWE3R";
const origin = "https://kadr.example";
// The action may render before the transition that enabled it has completed.
async function press(name: string) {
  const button = await screen.findByRole("button", { name });
  await waitFor(() => expect(button.hasAttribute("disabled")).toBe(false));
  await act(async () => {
    fireEvent.click(button);
  });
  expect(screen.getByRole("region").getAttribute("aria-busy")).toBe("false");
}
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(previewKadr).mockResolvedValue({ ok: true, data: draft });
  vi.mocked(createKadr).mockResolvedValue({
    ok: true,
    data: { job_id: job, duplicate: false },
  });
});

it("requires review and explicit confirmation, and only links to the created job", async () => {
  render(<KadrExport hireId={draft.hire_id} origin={origin} fa={false} />);
  expect(previewKadr).not.toHaveBeenCalled();
  await press("Review Kadr draft");
  await screen.findByText(draft.title);
  screen.getByText("Part-time");
  screen.getByText(draft.org_id);
  await press("Cancel");
  expect(createKadr).not.toHaveBeenCalled();
  await press("Review Kadr draft");
  await press("Create private draft");
  expect((await screen.findByRole("link")).getAttribute("href")).toBe(origin + "/jobs/" + job);
  expect(createKadr).toHaveBeenCalledWith(draft.hire_id, draft);
});

it("discards a stale preview before another attempt", async () => {
  vi.mocked(createKadr).mockResolvedValue({
    ok: false,
    problem: { status: 412 },
  });
  render(<KadrExport hireId={draft.hire_id} origin={origin} fa={false} />);
  await press("Review Kadr draft");
  await press("Create private draft");
  await screen.findByRole("alert");
  expect(screen.queryByText("Create private draft")).toBeNull();
  expect(screen.queryByRole("link")).toBeNull();
  screen.getByText("Review Kadr draft");
});

it("shows the original job on a Persian retry", async () => {
  vi.mocked(createKadr).mockResolvedValue({
    ok: true,
    data: { job_id: job, duplicate: true },
  });
  render(<KadrExport hireId={draft.hire_id} origin={origin} fa />);
  await press("بررسی پیش‌نویس کادر");
  await press("ساخت پیش‌نویس خصوصی");
  expect((await screen.findByRole("link")).getAttribute("href")).toBe(origin + "/fa/jobs/" + job);
  screen.getByText(/قبلاً به کادر رفته/);
});
