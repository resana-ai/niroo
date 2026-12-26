import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { CommandField, CommandPalette } from "@/components/command-palette";

const LINKS = [
  { href: "/dashboard", label: "Today" },
  { href: "/new-hires", label: "New hires" },
  { href: "/reports", label: "Reports" },
];
const CORE = "https://core.example/copilot?org=org_06H5K1P585V259SWNFDK6AWE3R";

describe("CommandPalette", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("opens with Ctrl+K and jumps to the page the person typed", () => {
    const go = vi.fn();
    render(<CommandPalette product="niroo" locale="en" links={LINKS} onNavigate={go} />);
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const dialog = screen.getByRole("dialog");
    const input = within(dialog).getByRole("combobox");
    expect(within(dialog).getAllByRole("option")).toHaveLength(3);
    fireEvent.change(input, { target: { value: "rep" } });
    expect(within(dialog).getAllByRole("option")).toHaveLength(1);
    fireEvent.keyDown(input, { key: "Enter" });
    expect(go).toHaveBeenCalledWith("/reports");
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("only offers pages outside the Resana Hire Stack", () => {
    render(<CommandPalette product="niroo" locale="en" links={LINKS} />);
    fireEvent.keyDown(window, { key: "k", metaKey: true });
    const kinds = screen.getAllByRole("option").map((option) => option.getAttribute("data-kind"));
    expect(new Set(kinds)).toEqual(new Set(["link"]));
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "zzz" } });
    expect(screen.queryAllByRole("option")).toHaveLength(0);
    expect(screen.getByText("Nothing matches. Try another word.")).toBeInTheDocument();
  });

  it("starts with the AI review for this workspace", () => {
    const open = vi.spyOn(window, "open").mockImplementation(() => null);
    render(<CommandPalette url={CORE} product="niroo" locale="en" links={LINKS} />);
    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    fireEvent.click(screen.getAllByRole("option")[0]!);
    expect(open).toHaveBeenCalledWith(
      CORE + "&lang=en&playbook=pipeline_insights&days=30",
      "_blank",
      "noopener,noreferrer",
    );
  });

  it("never forwards an arbitrary search to the Copilot URL", () => {
    const open = vi.spyOn(window, "open").mockImplementation(() => null);
    render(<CommandPalette url={CORE} product="niroo" locale="en" links={LINKS} />);
    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const input = screen.getByRole("combobox");
    fireEvent.change(input, { target: { value: "private@example.org" } });
    expect(screen.queryAllByRole("option")).toHaveLength(0);
    fireEvent.keyDown(input, { key: "Enter" });
    expect(open).not.toHaveBeenCalled();
    fireEvent.change(input, { target: { value: "market" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(open).toHaveBeenCalledWith(
      CORE + "&lang=en&playbook=market_comparison",
      "_blank",
      "noopener,noreferrer",
    );
  });

  it("closes on Escape and gives the focus back", () => {
    render(
      <>
        <CommandField locale="en" copilot={false} />
        <CommandPalette product="niroo" locale="en" links={LINKS} />
      </>,
    );
    const field = screen.getByRole("button", { name: "Jump to a page…" });
    field.focus();
    fireEvent.click(field);
    expect(screen.getByRole("combobox")).toHaveFocus();
    fireEvent.keyDown(window, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(field).toHaveFocus();
  });

  it.each([
    ["en", "Close search"],
    ["fa", "بستن جست‌وجو"],
  ])("lets someone leave %s search without selecting an action", (locale, label) => {
    const go = vi.fn();
    const open = vi.spyOn(window, "open").mockImplementation(() => null);
    render(
      <>
        <CommandField locale={locale} copilot />
        <CommandPalette url={CORE} product="niroo" locale={locale} links={LINKS} onNavigate={go} />
      </>,
    );
    const trigger = screen.getByRole("button");
    trigger.focus();
    fireEvent.click(trigger);
    const input = screen.getByRole("combobox");
    const exit = screen.getByRole("button", { name: label });
    fireEvent.change(input, { target: { value: "No matching page" } });
    for (const shiftKey of [false, true]) {
      fireEvent.keyDown(input, { key: "Tab", shiftKey });
      expect(exit).toHaveFocus();
      fireEvent.keyDown(exit, { key: "Tab", shiftKey });
      expect(input).toHaveFocus();
      expect(input).toHaveValue("No matching page");
    }
    fireEvent.keyDown(input, { key: "Tab", isComposing: true });
    expect(input).toHaveFocus();
    fireEvent.click(exit);
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(trigger).toHaveFocus();
    fireEvent.click(trigger);
    expect(screen.getByRole("combobox")).toHaveValue("");
    fireEvent.keyDown(screen.getByRole("combobox"), { key: "Tab" });
    fireEvent.keyDown(screen.getByRole("button", { name: label }), { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(trigger).toHaveFocus();
    expect(open).not.toHaveBeenCalled();
    expect(go).not.toHaveBeenCalled();
  });

  it("speaks Persian and lays the menu out right to left", () => {
    render(
      <CommandPalette
        url={CORE}
        product="niroo"
        locale="fa"
        links={[{ href: "/reports", label: "گزارش‌ها" }]}
      />,
    );
    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    const dialog = screen.getByRole("dialog", { name: "جست‌وجو و دستیار" });
    expect(dialog).toHaveAttribute("dir", "rtl");
    expect(
      within(dialog).getByRole("group", { name: "از دستیار رسانا بپرسید" }),
    ).toBeInTheDocument();
    expect(within(dialog).getByRole("group", { name: "برو به" })).toBeInTheDocument();
  });

  it("does not offer cross-workspace actions without an organization", () => {
    render(
      <CommandPalette url="https://core.example/copilot" product="niroo" locale="en" links={[]} />,
    );
    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    expect(screen.queryAllByRole("option")).toHaveLength(0);
  });
});
