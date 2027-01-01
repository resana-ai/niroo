import { act, fireEvent, render } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { afterEach, beforeAll, expect, it, vi } from "vitest";

const calls = vi.hoisted(() => ({ project: 0, mount: 0 }));

vi.mock(import("@resana/ui/iso/engine"), async (load) => {
  const real = await load();
  return {
    ...real,
    renderScene(...args: Parameters<typeof real.renderScene>) {
      calls.project++;
      return real.renderScene(...args);
    },
    mountScene(...args: Parameters<typeof real.mountScene>) {
      calls.mount++;
      return real.mountScene(...args);
    },
  };
});

beforeAll(async () => {
  // Load the browser entry by itself, before importing the server component.
  await import("@/components/landing-controls");
  expect(calls.project).toBe(0);
});

afterEach(() => {
  calls.mount = 0;
  vi.unstubAllGlobals();
});

async function hydrate(locale: string) {
  let runIdle!: () => void;
  const cancel = vi.fn();
  vi.stubGlobal("requestIdleCallback", (run: () => void) => {
    runIdle = run;
    return 23;
  });
  vi.stubGlobal("cancelIdleCallback", cancel);
  const { HiringScene } = await import("@/components/landing-scene");
  const view = (
    <HiringScene locale={locale} brand="Niroo" controls={null} cta={null} market={undefined}>
      <section id="workflow" />
    </HiringScene>
  );
  const host = document.createElement("div");
  document.body.append(host);
  host.innerHTML = renderToString(view);
  const svg = host.querySelector("svg.iso-scene")!;
  const piece = svg.querySelector('.iso-piece[data-part="1"]:not([data-i="0"])')!;
  const pins = host.querySelectorAll<HTMLButtonElement>("button[data-pin]");
  const path = piece.querySelector("path")!;
  expect(path).toBeInTheDocument();
  const { unmount } = render(view, { container: host, hydrate: true });
  expect(host.querySelector("svg.iso-scene")).toBe(svg);
  expect(piece.querySelector("path")).toBe(path);
  expect(svg).not.toHaveAttribute("data-live");
  expect(calls).toEqual({ project: 1, mount: 0 });
  return { host, svg, piece, pins, cancel, unmount, idle: () => act(() => runIdle()) };
}

it.each(["en", "fa"])("attaches the %s hero once without losing an early tap", async (locale) => {
  const { svg, piece, pins, idle, cancel } = await hydrate(locale);
  fireEvent.pointerDown(piece, { button: 0, pointerType: "touch", pointerId: 1 });
  fireEvent.pointerUp(piece, { button: 0, pointerType: "touch", pointerId: 1 });
  expect(svg).toHaveAttribute("data-live");
  expect(pins[1]).toHaveAttribute("aria-pressed", "true");
  expect(cancel).toHaveBeenCalledWith(23);
  idle();
  expect(calls).toEqual({ project: 1, mount: 1 });
  expect(pins[1]).toHaveAttribute("aria-pressed", "true");
});

it.each(["en", "fa"])("honours %s keyboard focus before idle", async (locale) => {
  const { svg, piece, pins, idle } = await hydrate(locale);
  act(() => pins[0]!.focus());
  expect(svg).toHaveAttribute("data-live");
  fireEvent.keyDown(pins[0]!, { key: locale === "fa" ? "ArrowLeft" : "ArrowRight" });
  idle();
  expect(pins[1]).toHaveFocus();
  expect(piece).toHaveAttribute("data-near");
  expect(calls.mount).toBe(1);
});

it("syncs an earlier step selection on idle and cleans up on navigation", async () => {
  const { host, svg, piece, idle, unmount } = await hydrate("en");
  const steps = host.querySelectorAll<HTMLButtonElement>("button[aria-pressed]:not([data-pin])");
  fireEvent.click(steps[1]!);
  expect(steps[1]).toHaveAttribute("aria-pressed", "true");
  expect(calls.mount).toBe(0);
  idle();
  expect(svg).toHaveAttribute("data-live");
  expect(piece).toHaveAttribute("data-near");
  expect(calls.mount).toBe(1);
  unmount();
  expect(svg).not.toHaveAttribute("data-live");
});

it("cancels a pending mount when the visitor leaves before idle", async () => {
  const { svg, cancel, idle, unmount } = await hydrate("fa");
  unmount();
  expect(cancel).toHaveBeenCalledWith(23);
  idle();
  window.dispatchEvent(new Event("beforeprint"));
  expect(svg).not.toHaveAttribute("data-live");
  expect(calls.mount).toBe(0);
});
