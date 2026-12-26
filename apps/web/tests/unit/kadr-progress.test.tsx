import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { KadrProgress } from "@/components/kadr-progress";

const status = {
  connected: true,
  available: true,
  job_id: "job_0123456789",
  status: "open",
  headcount: 3,
  applications: 12,
  interviewing: 4,
  offers: 1,
  hired: 2,
  updated_at: "2026-12-20T08:00:00Z",
};

test("shows how the Kadr job is doing and links to it", () => {
  render(<KadrProgress status={status} origin="https://kadr.example" fa={false} />);
  expect(screen.getByText("Applications").nextSibling).toHaveTextContent("12");
  expect(screen.getByText("Hired").nextSibling).toHaveTextContent("2");
  expect(screen.getByRole("link", { name: /Open in Kadr/ })).toHaveAttribute(
    "href",
    "https://kadr.example/jobs/job_0123456789",
  );
});

test("says so when Kadr does not answer", () => {
  render(
    <KadrProgress
      status={{ ...status, available: false, job_id: null }}
      origin="https://kadr.example"
      fa
    />,
  );
  expect(screen.getByRole("status")).toHaveTextContent("کادر جواب نداد");
  expect(screen.queryByRole("link")).toBeNull();
});
