import { act, fireEvent, render } from "@testing-library/react";
import { renderToString } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import { Station } from "@/components/hiring-art";
import { HiringScene } from "@/components/landing-scene";

// Composition and projection happen at module import, before either locale's test starts.
// Count those calls across the lifetime of the module, and mounts per hydrated view.
const calls = vi.hoisted(() => ({ compose: 0, project: 0, mount: 0 }));

vi.mock(import("@resana/ui/iso/devices"), async (load) => {
  const real = await load();
  return {
    ...real,
    deviceScene(...args: Parameters<typeof real.deviceScene>) {
      calls.compose++;
      return real.deviceScene(...args);
    },
  };
});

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

afterEach(() => {
  calls.mount = 0;
  vi.unstubAllGlobals();
});

it.each(["en", "fa"])("hydrates the %s hero once and keeps its pins in sync", (locale) => {
  expect(calls).toEqual({ compose: 1, project: 1, mount: 0 });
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
  expect(calls).toEqual({ compose: 1, project: 1, mount: 0 });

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
  expect(calls).toEqual({ compose: 1, project: 1, mount: 1 });
});

it.each(["en", "fa"])(
  "keeps the %s drawing visible without spending the first frame on motion",
  (locale) => {
    const idle = vi.fn(() => 22);
    const cancel = vi.fn();
    vi.stubGlobal("requestIdleCallback", idle);
    vi.stubGlobal("cancelIdleCallback", cancel);
    const { container, unmount } = render(
      <HiringScene locale={locale} brand="Niroo" controls={null} cta={null} market={undefined}>
        <section id="workflow" />
      </HiringScene>,
    );
    const svg = container.querySelector("svg.iso-scene")!;
    expect(svg.querySelector(".iso-piece path")).toBeInTheDocument();
    expect(calls.mount).toBe(0);
    expect(idle).toHaveBeenCalledOnce();
    const pin = container.querySelector<HTMLButtonElement>("button[data-pin]")!;
    act(() => pin.focus());
    expect(calls.mount).toBe(1);
    expect(pin).toHaveFocus();
    expect(cancel).toHaveBeenCalledWith(22);
    expect(svg).toHaveAttribute("data-live");
    unmount();
  },
);
