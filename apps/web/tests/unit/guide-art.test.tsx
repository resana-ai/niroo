import { fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import GuideArt from "@/components/guide-art";

afterEach(() => vi.unstubAllGlobals());

test.each(["en", "fa"])(
  "the %s resource map preserves links before drawing and names each numbered pin",
  (locale) => {
    const disconnect = vi.fn();
    vi.stubGlobal(
      "IntersectionObserver",
      class {
        observe() {}
        disconnect = disconnect;
      },
    );
    render(<GuideArt locale={locale} />);
    const list = screen.getByRole("list");
    const links = within(list).getAllByRole("link");
    expect(links).toHaveLength(3);
    expect(screen.getAllByRole("link")).toHaveLength(3);
    fireEvent.focusIn(links[0]!);
    expect(disconnect).toHaveBeenCalled();
    const pins = document.querySelectorAll("a[data-pin]");
    expect(pins).toHaveLength(3);
    pins.forEach((pin, index) => {
      expect(pin).toHaveAttribute("href", links[index]!.getAttribute("href"));
      expect(pin).toHaveAccessibleName(new RegExp("^" + pin.textContent));
      expect(pin).toHaveAccessibleName(new RegExp(pin.getAttribute("title")!));
    });
  },
);
