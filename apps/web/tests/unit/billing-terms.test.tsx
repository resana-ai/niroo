import { ToastProvider } from "@resana/ui/toast";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import { beforeEach, expect, it, vi } from "vitest";
import { ExtendHire } from "@/components/settings/extend-hire";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";
import { checkoutPrice } from "@/lib/format";

const { checkout } = vi.hoisted(() => ({ checkout: vi.fn() }));
vi.mock("@/lib/actions/owner", () => ({ checkout }));
beforeEach(() => {
  checkout.mockReset().mockResolvedValue({ ok: false, problem: { title: "Offline" } });
});

it("shows the exact amount instead of rounding a purchase to millions", () => {
  expect(checkoutPrice(14_900_000, "en")).toBe("1,490,000 toman");
  expect(checkoutPrice(34_900_000, "en")).toBe("3,490,000 toman");
  expect(checkoutPrice(7_450_000, "fa")).toBe("۷۴۵٬۰۰۰ تومان");
});

it.each(["en", "fa"] as const)(
  "binds the one-off extension to the displayed hire in %s",
  async (locale) => {
    const messages = locale === "en" ? en : fa;
    render(
      <NextIntlClientProvider locale={locale} messages={messages} timeZone="UTC">
        <ToastProvider>
          <ExtendHire hireId="hire_selected" expiresAt="2027-07-21T12:00:00Z" price={7_450_000} />
        </ToastProvider>
      </NextIntlClientProvider>,
    );
    expect(
      screen.getByText(
        (_, node) =>
          node?.tagName === "P" &&
          Boolean(node.textContent?.includes(checkoutPrice(7_450_000, locale))),
      ),
    ).toBeTruthy();
    expect(checkout).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: messages.settings.billing.extend }));
    await waitFor(() => expect(checkout).toHaveBeenCalledWith("extension", "hire_selected"));
    expect(checkout).toHaveBeenCalledTimes(1);
    expect(await screen.findByText("Offline")).toBeTruthy();
  },
);
