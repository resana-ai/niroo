import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";
import ErrorPage from "@/app/[locale]/error";
import { ChromeProvider } from "@/components/chrome";
import en from "@/i18n/messages/en.json";
import fa from "@/i18n/messages/fa.json";

// This boundary loads on healthy public pages too. Its fixed illustration
// should not pull in page-title keyword detection and its icon catalogue.
const catalog = vi.hoisted(() => vi.fn(() => null));
vi.mock("@resana/ui/page-art", () => ({ PageTitle: catalog }));

afterEach(() => vi.restoreAllMocks());

it.each(["en", "fa"])("keeps the %s error title, artwork and keyboard recovery", async (locale) => {
  const chrome = locale === "fa" ? fa.chrome : en.chrome;
  const user = userEvent.setup();
  const retry = vi.fn();
  const error = Object.assign(new Error("Unavailable"), { digest: "test-42" });
  const log = vi.spyOn(console, "error").mockImplementation(() => undefined);
  render(
    <ChromeProvider value={{ ...chrome, theme: chrome.themes }}>
      <ErrorPage error={error} retry={retry} />
    </ChromeProvider>,
  );
  expect(catalog).not.toHaveBeenCalled();
  const title = screen.getByRole("heading", { level: 1, name: chrome.errorTitle });
  expect(title.parentElement).toHaveAttribute("data-center", "true");
  const drawing = title.parentElement?.querySelector(".device-art-title svg");
  expect(drawing).toHaveAttribute("aria-hidden", "true");
  expect(drawing?.querySelector('.iso-piece[data-part="tools"] path')).toBeInTheDocument();
  expect(screen.getByText(chrome.errorBody)).toBeVisible();
  expect(screen.getByText(error.digest)).toBeVisible();
  expect(log).toHaveBeenCalledWith(error);
  await user.tab();
  expect(screen.getByRole("button", { name: chrome.retry })).toHaveFocus();
  await user.keyboard("{Enter}");
  expect(retry).toHaveBeenCalledOnce();
  await user.tab();
  const home = screen.getByRole("link", { name: chrome.home });
  expect(home).toHaveFocus();
  expect(home).toHaveAttribute("href", "/");
});
