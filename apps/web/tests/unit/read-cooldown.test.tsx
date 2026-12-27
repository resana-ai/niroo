import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { ReadCooldown } from "@/components/read-cooldown";

const { refresh } = vi.hoisted(() => ({ refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

beforeEach(() => {
  vi.useFakeTimers();
  refresh.mockReset();
});
afterEach(() => {
  vi.useRealTimers();
});

it("waits without automatically resending and only refreshes the current page", () => {
  render(<ReadCooldown retryAfter="2" fa={false} />);
  const reload = screen.getByRole("button", { name: "Reload page" });
  expect(reload).toHaveAttribute("type", "button");
  expect(reload).toBeDisabled();
  fireEvent.click(reload);
  act(() => vi.advanceTimersByTime(1000));
  expect(screen.getByText("Try again in 1 second.")).toBeVisible();
  expect(reload).toBeDisabled();
  act(() => vi.advanceTimersByTime(1000));
  expect(reload).toBeEnabled();
  expect(refresh).not.toHaveBeenCalled();
  fireEvent.click(reload);
  expect(refresh).toHaveBeenCalledExactlyOnceWith();
  expect(reload).toBeDisabled();
});

it.each([null, "", "bad", "-1", "1.5"])(
  "uses a conservative minute when the delay is %s",
  (value) => {
    render(<ReadCooldown fa retryAfter={value} />);
    expect(screen.getByText(/۶۰ ثانیه/)).toBeVisible();
    expect(screen.getByRole("button", { name: "بارگیری دوباره" })).toBeDisabled();
    expect(refresh).not.toHaveBeenCalled();
  },
);

it("allows a manual retry right away after the phone was asleep through the deadline", () => {
  render(<ReadCooldown fa={false} retryAfter="28" />);
  expect(screen.getByRole("button")).toBeDisabled();
  vi.setSystemTime(Date.now() + 32000);
  fireEvent(document, new Event("visibilitychange"));
  expect(screen.getByRole("button")).toBeEnabled();
  expect(screen.getByRole("status")).toHaveTextContent("You can try again now.");
  expect(refresh).not.toHaveBeenCalled();
});
