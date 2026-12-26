import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { ProjectFilters } from "@/components/project-filters";
import { hiresHref, readFilters } from "@/lib/hire-filters";

const replace = vi.fn();
vi.mock("@/i18n/navigation", () => ({ useRouter: () => ({ replace }) }));

beforeEach(() => replace.mockClear());

it("keeps every filter in the address and ignores what it does not know", () => {
  const asked = "/hires?q=barista&city=Shiraz&stage=screening&capacity=multiple&pending=1&page=3";
  const query = Object.fromEntries(new URL(asked, "http://x").searchParams);
  expect(hiresHref(readFilters(query))).toBe(asked);
  expect(hiresHref(readFilters({ show: "x", stage: "y", capacity: "z", page: "-4" }))).toBe(
    "/hires",
  );
  expect(readFilters({ show: "closed", stage: "screening" }).stage).toBe("");
});

it("asks the server for several filters at once, starts at page one and clears them all", () => {
  vi.useFakeTimers();
  const filters = readFilters({ city: "Shiraz", pending: "1", page: "4" });
  render(<ProjectFilters filters={filters} total={0} cities={["Shiraz", "Tehran"]} />);
  fireEvent.change(screen.getByLabelText("Capacity"), { target: { value: "multiple" } });
  expect(replace).toHaveBeenLastCalledWith("/hires?city=Shiraz&capacity=multiple&pending=1", {
    scroll: false,
  });
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "باريستا" } });
  act(() => vi.advanceTimersByTime(400));
  expect(replace).toHaveBeenLastCalledWith(
    `/hires?${new URLSearchParams({ q: "باريستا", city: "Shiraz", pending: "1" })}`,
    { scroll: false },
  );
  expect(screen.getByRole("status").textContent).toBe("0 projects");
  const language = screen.getByRole("button", { name: "فارسی" });
  expect(language.textContent).toBe("FA");
  fireEvent.click(language);
  expect(screen.getByRole("button", { name: "English" }).textContent).toBe("EN");
  expect(screen.getByText(/پروژه‌ای پیدا نشد/)).toBeTruthy();
  fireEvent.click(screen.getByText("پاک کردن همه"));
  expect(replace).toHaveBeenLastCalledWith("/hires", { scroll: false });
  vi.useRealTimers();
});

it("opens with the page locale and matching reading direction", () => {
  render(<ProjectFilters filters={readFilters({})} locale="fa" total={130} cities={["شیراز"]} />);
  const filters = screen.getByRole("region", { name: "فیلتر پروژه‌ها" });
  expect(filters.getAttribute("dir")).toBe("rtl");
  expect(screen.getByRole("status").textContent).toBe("۱۳۰ پروژه");
});

it.each(["en", "fa"])("can enter an unlisted city in %s and clear a pending edit", (locale) => {
  const filters = readFilters({ page: "3", pending: "1" });
  const cities = Array.from({ length: 200 }, (_, i) => "City" + i);
  render(
    <ProjectFilters
      citiesTruncated
      cities={cities}
      filters={filters}
      total={201}
      locale={locale}
    />,
  );
  const city = () => screen.getByLabelText(locale === "fa" ? "شهر" : "City") as HTMLInputElement;
  fireEvent.change(city(), { target: { value: "  رشت  " } });
  expect(replace).not.toHaveBeenCalled();
  fireEvent.click(
    screen.getByRole("button", { name: locale === "fa" ? "اعمال شهر" : "Apply city" }),
  );
  expect(replace).toHaveBeenLastCalledWith(hiresHref({ ...filters, city: "رشت", page: 1 }), {
    scroll: false,
  });
  fireEvent.change(city(), { target: { value: "City180" } });
  fireEvent.click(screen.getByText(locale === "fa" ? "پاک کردن همه" : "Clear all"));
  expect(city().value).toBe("");
  expect(replace).toHaveBeenLastCalledWith("/hires", { scroll: false });
});
