import { ToastProvider } from "@resana/ui/toast";
import { render, screen, within } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactNode } from "react";
import { describe, expect, it, vi } from "vitest";
import { ApprovalCard } from "@/components/approval-card";
import messages from "@/i18n/messages/en.json";
import type { Approval } from "@/lib/api/types";

vi.mock("@/lib/actions/owner", () => ({ decideApproval: vi.fn() }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children }: { href: string; children: ReactNode }) => (
    <a href={href}>{children}</a>
  ),
}));

function card(over: Partial<Approval>): Approval {
  return {
    id: "pa_1",
    action: "publish",
    hire_id: "hire_1",
    role_title: "Barista",
    summary: "Publish the ad",
    payload: {},
    required_power: "publish",
    status: "pending",
    approval_request_id: null,
    created_at: new Date().toISOString(),
    can_decide: true,
    version: 1,
    ...over,
  };
}

function show(approval: Approval) {
  return render(
    <NextIntlClientProvider locale="en" messages={messages}>
      <ToastProvider>
        <ApprovalCard approval={approval} />
      </ToastProvider>
    </NextIntlClientProvider>,
  );
}

describe("ApprovalCard", () => {
  it("shows the question and the answer Niroo drafted before the owner decides", () => {
    show(
      card({
        action: "answer_question",
        summary: "Answer “Is there free staff food?”: Yes, one free meal per shift.",
        payload: {
          question_id: "cq_1",
          question: "Is there free staff food?",
          answer: "Yes, one free meal per shift.",
          add_to_fact_sheet: true,
        },
      }),
    );
    const article = screen.getByRole("article");
    expect(within(article).getByText("Answer to candidates")).toBeInTheDocument();
    expect(
      within(article).getByText("Send this answer to the people who asked about “Barista”"),
    ).toBeInTheDocument();
    expect(within(article).getByText("They asked").nextElementSibling?.textContent).toBe(
      "Is there free staff food?",
    );
    expect(within(article).getByText("Niroo would answer").nextElementSibling?.textContent).toBe(
      "Yes, one free meal per shift.",
    );
    expect(
      within(article).getByText("The answer is also added to the ad for future candidates."),
    ).toBeInTheDocument();
    expect(within(article).getByRole("button", { name: "Approve" })).toBeEnabled();
    expect(within(article).getByRole("button", { name: "Reject" })).toBeEnabled();
  });

  it("keeps the note about the ad out when the answer is not added to it", () => {
    show(
      card({
        action: "answer_question",
        payload: { question: "Is parking free?", answer: "Yes.", add_to_fact_sheet: false },
      }),
    );
    expect(screen.getByText("Is parking free?")).toBeInTheDocument();
    expect(
      screen.queryByText("The answer is also added to the ad for future candidates."),
    ).toBeNull();
  });

  it("offers no buttons to someone who may not decide", () => {
    show(card({ can_decide: false }));
    expect(screen.queryByRole("button", { name: "Approve" })).toBeNull();
    expect(
      screen.getByText("Only the owner or an approver with this power can decide."),
    ).toBeInTheDocument();
  });
});
