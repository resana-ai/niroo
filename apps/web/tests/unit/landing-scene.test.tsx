import { deviceScene } from "@resana/ui/iso/devices";
import { mountScene, renderScene } from "@resana/ui/iso/engine";
import { act, fireEvent, render } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import { Station } from "@/components/hiring-art";
import { HiringScene } from "@/components/landing-scene";

vi.mock("@resana/ui/iso/devices", { spy: true });
vi.mock("@resana/ui/iso/engine", { spy: true });

afterEach(() => {
  vi.unstubAllGlobals();
});

it.each(["en", "fa"])("hydrates the %s hero once and keeps its pins in sync", (locale) => {
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      observe() {}
      disconnect() {}
    },
  );
  const view = (
    <HiringScene
      locale={locale}
      brand="Niroo"
      controls={null}
      cta={<a href="/auth/login">Start</a>}
      market={undefined}
    >
      <section id="workflow">
        <Station index={0} />
      </section>
    </HiringScene>
  );
  const host = document.createElement("div");
  document.body.append(host);
  host.innerHTML = renderToString(view);
  const svg = host.querySelector("svg.iso-scene")!;
  const piece = svg.querySelector('[data-part="1"]')!;
  const pins = host.querySelectorAll<HTMLButtonElement>("button[data-pin]");
  expect(pins).toHaveLength(3);
  expect(piece).toBeInTheDocument();
  expect(host.querySelector("#workflow .iso-piece")).toBeNull();
  expect(deviceScene).toHaveBeenCalledTimes(1);
  expect(renderScene).toHaveBeenCalledTimes(1);

  vi.mocked(mountScene).mockClear();
  render(view, { container: host, hydrate: true });
  expect(svg).toHaveAttribute("data-live");
  act(() => pins[0]!.focus());
  fireEvent.keyDown(pins[0]!, { key: locale === "fa" ? "ArrowLeft" : "ArrowRight" });
  expect(pins[1]).toHaveFocus();
  fireEvent.click(pins[1]!);
  expect(pins[1]).toHaveAttribute("aria-pressed", "true");
  expect(piece).toHaveAttribute("data-near");
  fireEvent.keyDown(pins[1]!, { key: "Escape" });
  expect(pins[1]).toHaveAttribute("aria-pressed", "false");
  expect(host.querySelector("svg.iso-scene")).toBe(svg);
  expect(mountScene).toHaveBeenCalledTimes(1);
  expect(renderScene).toHaveBeenCalledTimes(1);
});
