import { afterEach, expect, it, vi } from "vitest";
import { deviceScene } from "../iso/devices";
import { mountScene, renderScene, type Scene, type Solid, type Vec3 } from "../iso/engine";

function picture(scene: Scene) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.innerHTML = renderScene(scene);
  return svg;
}

function frames() {
  const motion = Object.assign(new EventTarget(), { matches: false });
  vi.stubGlobal("matchMedia", () => motion);
  vi.stubGlobal("IntersectionObserver", undefined);
  let frame: FrameRequestCallback | undefined;
  vi.stubGlobal("requestAnimationFrame", (callback: FrameRequestCallback) => {
    frame = callback;
    return 1;
  });
  vi.stubGlobal("cancelAnimationFrame", () => { frame = undefined; });
  return {
    motion,
    step(now: number) {
      const run = frame;
      frame = undefined;
      if (!run) throw new Error("Expected a scheduled drawing");
      run(now);
    },
  };
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

it("projects the top face and orders overlapping layers without sorting a distant block into the stack", () => {
  const tile = (id: string, z: number, x = 110) => ({
    id, solids: [{ at: [x, 95, z], size: [10, 10, 2] } satisfies Solid],
  });
  const svg = picture({ parts: [tile("cap", 4), tile("far", -2, 250), tile("base", -2), tile("middle", 0)] });
  const pieces = [...svg.querySelectorAll(".iso-piece")];
  expect(pieces.map((piece) => piece.getAttribute("data-part"))).toEqual(["base", "middle", "cap", "far"]);
  expect(pieces[0]!.querySelector(".iso-cap")!.getAttribute("d")).toBe("M0 0L7.1 3.9L0 7.8L-7.1 3.9Z");
  expect(pieces[0]!.nextElementSibling).toHaveClass("iso-flows");
});

it("projects disjoint bounds once per solid instead of rereading coordinates for each pair", () => {
  function reads(count: number) {
    let calls = 0;
    const solids = Array.from({ length: count }, (_, i): Solid => ({
      get at(): Vec3 {
        calls++;
        return [i * 300, 0, 0];
      },
      size: [10, 10, 2],
    }));
    expect(renderScene({ parts: [{ id: "row", solids }] })).toContain("iso-cap");
    return calls;
  }
  const small = reads(6);
  expect(small).toBeGreaterThan(0);
  expect(reads(12)).toBeLessThanOrEqual(2 * small);
});

it("projects a marked face once at mount, repairs stale paths and keeps matching paths intact", () => {
  const { step } = frames();
  let reads = 0;
  let pinReads = 0;
  const solid: Solid = {
    at: [110, 95, 0], size: [14, 16, 2],
    get marks() {
      reads++;
      return [{ circle: [6, 6, 3] as const }];
    },
  };
  const scene: Scene = {
    parts: [{
      id: "desk", solids: [solid],
      get pin(): Vec3 {
        pinReads++;
        return [117, 103, 6];
      },
    }],
  };
  const svg = picture(scene);
  const expected = svg.innerHTML;
  const cap = svg.querySelector(".iso-cap")!;
  const written = vi.spyOn(cap, "setAttribute");
  svg.querySelector(".iso-mark")!.setAttribute("d", "M0 0");
  reads = 0;
  const live = mountScene(svg, scene, { pins: new Map([["desk", document.createElement("button")]]) });
  try {
    expect(reads).toBe(1);
    expect(svg.innerHTML).toBe(expected);
    expect(svg.querySelector(".iso-cap")).toBe(cap);
    expect(written).not.toHaveBeenCalledWith("d", expect.any(String));
    step(16);
    expect(pinReads).toBe(1);
  } finally {
    live.destroy();
  }
});

it("keeps the landing illustration, moving cubes and replacement controls aligned through a turn", () => {
  const { motion, step } = frames();
  const scene = deviceScene([
    { id: "0", device: "broadcast" },
    { id: "1", device: "agent" },
    { id: "2", device: "booking" },
  ]);
  const svg = picture(scene);
  const piece = svg.querySelector<SVGGElement>('.iso-piece[data-part="1"][data-key]')!;
  const paths = () => [...piece.querySelectorAll("path")].map((path) => path.getAttribute("d"));
  const rest = paths();
  const pin = document.createElement("button");
  const pins = new Map([["1", pin]]);
  const pressed = vi.fn();
  const live = mountScene(svg, scene, { pins, onPress: pressed });
  try {
    const original = pin.style.left;
    expect(original).toMatch(/%$/);
    const cubes = [...svg.querySelectorAll(".iso-cube")];
    expect(cubes).toHaveLength(6);
    expect(cubes[0]!.children.length).toBeGreaterThan(0);
    const target = piece.querySelector("path")!;
    target.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true }));
    target.dispatchEvent(new MouseEvent("pointerup", { bubbles: true }));
    expect(pressed).toHaveBeenCalledWith("1");
    expect(piece).toHaveAttribute("data-on");
    const replacement = document.createElement("button");
    pins.set("1", replacement);
    live.focus("1");
    step(16);
    expect(piece).toHaveAttribute("data-near");
    expect(replacement.style.left).toBe(original);
    live.turn(0.5);
    step(32);
    expect(paths()).not.toEqual(rest);
    expect(replacement.style.left).not.toBe(original);
    expect(cubes.every((cube) => cube.innerHTML === cubes[0]!.innerHTML)).toBe(true);
    expect(cubes[0]!.getAttribute("transform")).not.toBe(cubes[1]!.getAttribute("transform"));
    motion.matches = true;
    motion.dispatchEvent(new Event("change"));
    step(48);
    expect(paths()).toEqual(rest);
    expect(replacement.style.left).toBe(original);
    expect(piece).toHaveAttribute("data-on");
  } finally {
    live.destroy();
  }
  expect(svg.querySelector(".iso-cube")).toBeNull();
  expect(svg).not.toHaveAttribute("data-live");
});
