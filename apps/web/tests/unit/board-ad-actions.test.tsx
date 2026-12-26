import { ToastProvider } from "@resana/ui/toast";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { NextIntlClientProvider } from "next-intl";
import { describe, expect, it, vi } from "vitest";
import { BoardAdActions } from "@/components/board-ad-actions";
import { RemoveAgain } from "@/components/remove-again";
import messages from "@/i18n/messages/en.json";
import { removePublication, readBoardApplicants } from "@/lib/actions/owner";

vi.mock("@/lib/actions/owner", () => ({
  readBoardApplicants: vi.fn(async () => ({ ok: true, data: undefined })),
  removePublication: vi.fn(async () => ({ ok: true, data: undefined })),
}));

function show(canRead: boolean) {
  return render(
    <NextIntlClientProvider locale="en" messages={messages}>
      <ToastProvider>
        <BoardAdActions hireId="hire_1" publicationId="pub_1" canRead={canRead} />
      </ToastProvider>
    </NextIntlClientProvider>,
  );
}

describe("BoardAdActions", () => {
  it("asks the paired browser to read the board's applicants now", async () => {
    show(true);
    await userEvent.click(screen.getByRole("button", { name: "Read applicants now" }));
    await waitFor(() => expect(readBoardApplicants).toHaveBeenCalledWith("pub_1", "hire_1"));
    expect(await screen.findByText(/reads the applicants now/)).toBeInTheDocument();
  });

  it("closes the ad only after the owner confirms", async () => {
    show(false);
    expect(screen.queryByRole("button", { name: "Read applicants now" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Close ad" }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText(/People who already applied stay/)).toBeInTheDocument();
    expect(removePublication).not.toHaveBeenCalled();
    await userEvent.click(within(dialog).getByRole("button", { name: "Close ad" }));
    await waitFor(() => expect(removePublication).toHaveBeenCalledWith("pub_1", "hire_1"));
  });
});

describe("RemoveAgain", () => {
  it("retries taking the post down from the business's own channel", async () => {
    render(
      <NextIntlClientProvider locale="en" messages={messages}>
        <ToastProvider>
          <RemoveAgain hireId="hire_1" publicationId="pub_own" />
        </ToastProvider>
      </NextIntlClientProvider>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Remove again" }));
    await waitFor(() => expect(removePublication).toHaveBeenCalledWith("pub_own", "hire_1"));
    expect(await screen.findByText("Taking the post down again.")).toBeInTheDocument();
  });
});
