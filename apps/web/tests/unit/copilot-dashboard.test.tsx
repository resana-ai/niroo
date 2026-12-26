import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it } from "vitest";
import { CopilotLauncher } from "@/components/copilot-launcher";

const base = "https://core.example/copilot";
const org = "org_06H5K1P585V259SWNFDK6AWE3R";
it("leads an empty workspace with a review and keeps the requested period", () => {
  render(<CopilotLauncher dashboard base={base} org={org} items={[]} />);
  const link = screen.getByRole("link");
  expect(link.getAttribute("href")).toBe(
    base + "?org=" + org + "&lang=en&playbook=pipeline_insights&days=30",
  );
  expect(link.getAttribute("referrerpolicy")).toBe("no-referrer");
  fireEvent.change(screen.getByRole("combobox"), { target: { value: "7" } });
  fireEvent.click(screen.getByRole("button", { name: "Hiring activity" }));
  expect(link.getAttribute("href")).toContain("playbook=pipeline_snapshot&days=7");
  fireEvent.click(screen.getByRole("button", { name: "Market comparison" }));
  expect(link.getAttribute("href")).toBe(
    base + "?org=" + org + "&lang=en&playbook=market_comparison",
  );
  expect(screen.queryByRole("combobox")).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "فارسی" }));
  expect(link.getAttribute("href")).toContain("lang=fa");
  expect(screen.getByRole("region").getAttribute("dir")).toBe("rtl");
});
it("does not offer a handoff without a linked workspace", () => {
  render(<CopilotLauncher dashboard base={base} org={null} items={[]} />);
  expect(screen.queryByRole("link")).toBeNull();
});

it("keeps the workspace review first and adds product context only on request", () => {
  render(
    <CopilotLauncher
      dashboard
      base={base}
      org={org}
      items={[{ value: "hire_06H5K1P585V259SWNFDK6AWE3R", label: "Local display only" }]}
    />,
  );
  expect(screen.getByRole("link").getAttribute("href")).toContain(
    "playbook=pipeline_insights&days=30",
  );
  fireEvent.click(screen.getByRole("button", { name: "Review a hiring project" }));
  expect(screen.getByRole("link", { name: "Preview in Copilot" }).getAttribute("href")).toBe(
    base + "?org=" + org + "&lang=en&playbook=niroo_hire#hire_id=hire_06H5K1P585V259SWNFDK6AWE3R",
  );
});
