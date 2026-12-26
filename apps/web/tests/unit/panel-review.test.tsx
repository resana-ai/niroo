import { fireEvent, render, screen } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { expect, it } from "vitest";
import { PanelReview, ReviewScope } from "@/components/panel-review";
import { PanelHeader } from "@/components/hiring-scene";

const org = "org_06H5K1P585V259SWNFDK6AWE3R";
const root = "https://core.example/copilot?org=" + org;
const trusted = root + "&lang=en&playbook=pipeline_insights&days=30";
function view(href: string | null, subject: string) {
  return (
    <NextIntlClientProvider locale="en" timeZone="UTC" messages={{}}>
      <ReviewScope href={href}>
        <PanelHeader initial={2} compact review="niroo_hire" subject={subject}>
          <h1>Private record</h1>
        </PanelHeader>
      </ReviewScope>
    </NextIntlClientProvider>
  );
}
it("keeps the signed-in record in the fragment and supports keyboard changes on the drawing", () => {
  const { container } = render(view(trusted, "hire_06H5K1GFN5TBK1MTNVRA5BD9V0"));
  const link = screen.getByRole("link");
  expect(link.getAttribute("href")).toBe(
    root + "&lang=en&playbook=niroo_hire&guidance=risks#hire_id=hire_06H5K1GFN5TBK1MTNVRA5BD9V0",
  );
  expect(link.getAttribute("referrerpolicy")).toBe("no-referrer");
  const trigger = screen.getByRole("button", { name: "Explore hiring steps" });
  const selected = () =>
    Array.from(container.querySelectorAll("dialog button[aria-pressed]")).map((x) =>
      x.getAttribute("aria-pressed"),
    );
  expect(selected()).toEqual(["false", "false", "true"]);
  fireEvent.keyDown(trigger, { key: "ArrowRight" });
  expect(selected()).toEqual(["true", "false", "false"]);
});
it("omits unauthorized or invalid handoffs but keeps the illustration usable", () => {
  const { rerender } = render(view(null, "hire_06H5K1GFN5TBK1MTNVRA5BD9V0"));
  expect(screen.queryByRole("link")).toBeNull();
  rerender(view(trusted, "candidate@example.com"));
  expect(screen.queryByRole("link")).toBeNull();
  rerender(view("http://bad.example/copilot?org=" + org, "hire_06H5K1GFN5TBK1MTNVRA5BD9V0"));
  expect(screen.queryByRole("link")).toBeNull();
  expect(screen.getByRole("button", { name: "Explore hiring steps" })).toBeTruthy();
});
it("rebuilds the organization review without carrying page query parameters or applicant data", () => {
  render(
    <NextIntlClientProvider locale="fa" timeZone="UTC" messages={{}}>
      <ReviewScope href={trusted + "&q=private&external=1"}>
        <PanelReview review="pipeline_insights" subject="hidden@example.com" />
      </ReviewScope>
    </NextIntlClientProvider>,
  );
  expect(screen.getByRole("link").getAttribute("href")).toBe(
    root + "&lang=fa&playbook=pipeline_insights&days=30",
  );
});
