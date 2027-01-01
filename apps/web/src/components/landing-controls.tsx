"use client";

import { type Mounted, mountScene } from "@resana/ui/iso/engine";
import { ArrowUpRight, Braces, CalendarCheck, ChevronDown, Mic, Users } from "lucide-react";
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { chapters } from "./feature-chapters";
import { copy, isStep } from "./hiring-art";
import { scene } from "./landing-model";
import { navigateResources } from "./resource-keys";
import styles from "./hiring-scene.module.css";

const icons = [Mic, Users, CalendarCheck] as const;

export type Props = {
  brand: ReactNode;
  controls: ReactNode;
  cta: ReactNode;
  children: ReactNode;
  locale: string;
  market: string | undefined;
};

export function LandingControls({
  brand,
  controls,
  cta,
  children,
  locale,
  market,
  illustration,
}: Props & { illustration: ReactNode }) {
  const [pinned, setPinned] = useState<number | null>(null);
  const [hover, setHover] = useState<number | null>(null);
  const [focused, setFocused] = useState<number | null>(null);
  const [automatic, setAutomatic] = useState(0);
  const [cycling, setCycling] = useState(false);
  const container = useRef<HTMLDivElement>(null);
  const drawing = useRef<Mounted | null>(null);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const selected = hover ?? focused ?? pinned;
  const active = selected ?? automatic;
  const running = cycling && selected === null;
  const toggle = useCallback((index: number) => {
    setPinned((current) => (current === index ? null : index));
  }, []);

  const currentStep = useRef(0);
  useEffect(() => {
    currentStep.current = active;
    drawing.current?.focus(String(active));
  }, [active]);

  useEffect(() => {
    const root = container.current;
    const svg = root?.querySelector("svg");
    if (!root || !svg) return;

    // Keep geometry and animation setup out of hydration. Capture the first
    // input on the parent so the SVG can still receive that very same event.
    const waiting = new window.AbortController();
    let idle: number | undefined;
    const start = () => {
      if (waiting.signal.aborted) return;
      waiting.abort();
      if (idle !== undefined) window.cancelIdleCallback(idle);
      const pins = new Map<string, HTMLElement>();
      for (const pin of root.querySelectorAll<HTMLButtonElement>("button[data-pin]")) {
        if (pin.dataset.pin) pins.set(pin.dataset.pin, pin);
      }
      const mounted = mountScene(svg, scene, {
        pins,
        onHover: (id) => setHover(isStep(id) ? Number(id) : null),
        onPress: (id) => {
          if (isStep(id)) toggle(Number(id));
        },
      });
      mounted.focus(String(currentStep.current));
      drawing.current = mounted;
    };
    if (typeof window.requestIdleCallback === "function") {
      const options = { capture: true, signal: waiting.signal };
      root.addEventListener("pointerdown", start, options);
      root.addEventListener("pointermove", start, options);
      root.addEventListener("focusin", start, options);
      window.addEventListener("beforeprint", start, options);
      idle = window.requestIdleCallback(start, { timeout: 250 });
    } else {
      start();
    }
    return () => {
      if (idle !== undefined && !waiting.signal.aborted) window.cancelIdleCallback(idle);
      waiting.abort();
      drawing.current?.destroy();
      drawing.current = null;
    };
  }, [toggle]);

  useEffect(() => {
    const root = container.current;
    if (!root || typeof IntersectionObserver === "undefined") return;
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    let visible = false;
    const sync = () => setCycling(visible && !media.matches);
    const observer = new IntersectionObserver(([entry]) => {
      visible = Boolean(entry?.isIntersecting);
      sync();
    });
    media.addEventListener("change", sync);
    observer.observe(root);
    return () => {
      media.removeEventListener("change", sync);
      observer.disconnect();
    };
  }, []);

  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => setAutomatic((i) => (i + 1) % icons.length), 4500);
    return () => window.clearInterval(timer);
  }, [running]);

  function move(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    if (
      event.ctrlKey ||
      event.metaKey ||
      event.altKey ||
      event.shiftKey ||
      event.nativeEvent.isComposing
    )
      return;
    const delta = locale === "fa" ? -1 : 1;
    const destinations: Record<string, number> = {
      Home: 0,
      End: icons.length - 1,
      ArrowDown: index + 1,
      ArrowUp: index - 1,
      ArrowRight: index + delta,
      ArrowLeft: index - delta,
    };
    if (event.key === "Escape") {
      setPinned(null);
      setFocused(null);
      setHover(null);
    }
    const next = destinations[event.key];
    if (next !== undefined) {
      event.preventDefault();
      setHover(null);
      const target = (next + icons.length) % icons.length;
      if (event.currentTarget.hasAttribute("data-pin")) {
        container.current
          ?.querySelector<HTMLButtonElement>(`button[data-pin="${target}"]`)
          ?.focus();
      } else {
        buttons.current[target]?.focus();
      }
    }
  }
  const fa = locale === "fa";
  const [heading, body, hint, ...steps] = copy[fa ? "fa" : "en"];
  return (
    <div className={styles.page}>
      <div className={styles.wrap}>
        <header className={styles.nav}>
          <div className={styles.brand}>{brand}</div>
          <nav className={styles.jump}>
            <details
              className={styles.menu}
              onToggle={({ currentTarget }) => {
                if (currentTarget.open && !currentTarget.querySelector("a:focus")) {
                  currentTarget.querySelector(":scope > div")?.scrollTo?.(0, 0);
                }
              }}
              onKeyDown={navigateResources}
              onBlur={(event) => {
                if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget))
                  event.currentTarget.open = false;
              }}
            >
              <summary>
                {fa ? "پروژه‌های جذب" : "Hiring projects"}
                <ChevronDown size={15} aria-hidden />
              </summary>
              <div>
                <section>
                  <a
                    className={styles.chapterTitle}
                    href={`/reference/index.html?lang=${fa ? "fa" : "en"}&section=handbook`}
                  >
                    {fa ? "راهنمای امکانات" : "Feature guides"}
                    <ArrowUpRight size={16} aria-hidden />
                  </a>
                  {chapters.map((chapter) => (
                    <a
                      key={chapter.id}
                      href={`/reference/index.html?lang=${fa ? "fa" : "en"}&section=handbook&item=${chapter.id}`}
                    >
                      {fa ? chapter.fa : chapter.en}
                    </a>
                  ))}
                </section>
                <section>
                  <strong>{fa ? "جریان کار" : "How it works"}</strong>

                  {steps.map(([label], index) => {
                    const Icon = icons[index] ?? icons[0];
                    return (
                      <a
                        key={label}
                        href={"#feature-" + index}
                        onClick={(event) => {
                          setPinned(index);
                          event.currentTarget.closest("details")?.removeAttribute("open");
                        }}
                      >
                        <Icon size={18} aria-hidden />
                        {label}
                      </a>
                    );
                  })}
                  <a href={`/reference/index.html?lang=${fa ? "fa" : "en"}&section=workflows`}>
                    <ArrowUpRight size={18} aria-hidden />
                    {fa ? "گردش‌های دستیار" : "Copilot workflows"}
                  </a>
                  <a href={`/reference/index.html?lang=${fa ? "fa" : "en"}&section=events`}>
                    <ArrowUpRight size={18} aria-hidden />
                    {fa ? "اتصال‌ها" : "Integrations"}
                  </a>
                  <a href={fa ? "/reference/index.html?lang=fa" : "/reference/index.html?lang=en"}>
                    <Braces size={18} aria-hidden />
                    {fa ? "مستندات توسعه‌دهندگان" : "Developer docs"}
                  </a>
                </section>
              </div>
            </details>
            <a
              className={styles.resourceLink}
              href={`/reference/index.html?lang=${fa ? "fa" : "en"}&section=workflows`}
            >
              {fa ? "کارهای دستیار" : "AI workflows"}
            </a>
            <a
              className={styles.resourceLink}
              href={`/reference/index.html?lang=${fa ? "fa" : "en"}&section=events`}
            >
              {fa ? "اتصال‌ها" : "Integrations"}
            </a>
            <a href={fa ? "/fa/docs" : "/docs"}>{fa ? "راهنما" : "Docs"}</a>
            <a className={styles.howLink} href="#workflow">
              {fa ? "روند کار" : "How it works"}
            </a>
            <a href="#network">{fa ? "محصولات رسانا" : "Resana Hire"}</a>
          </nav>
          <nav className={styles.links}>
            {market && (
              <a className={styles.market} href={market}>
                {locale === "fa" ? "جست‌وجو در بازار کار" : "Explore the job market"}
              </a>
            )}
            {controls}
          </nav>
        </header>
        <div className={styles.hero}>
          <div className={styles.intro}>
            <h1>{heading}</h1>
            <p>{body}</p>
            <div className={styles.cta}>
              {cta}
              <small>{hint}</small>
            </div>
          </div>
          <div>
            <div className={styles.art} data-running={running} ref={container}>
              <div className="iso-stage">
                {illustration}
                {steps.map(([label], index) => (
                  <button
                    key={label}
                    type="button"
                    className="iso-tag"
                    data-pin={index}
                    data-near={active === index}
                    aria-pressed={pinned === index}
                    onFocus={() => setFocused(index)}
                    onBlur={() => setFocused(null)}
                    onKeyDown={(event) => move(event, index)}
                    onPointerEnter={() => setHover(index)}
                    onPointerLeave={() => setHover(null)}
                    onClick={() => toggle(index)}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>
            <p className={styles.hint}>
              {locale === "fa"
                ? "برای بررسی هر مرحله، روی تصویر یا عنوان آن بزنید."
                : "Select a part of the illustration or a step below to explore."}
            </p>
          </div>
        </div>
        <div className={styles.steps}>
          {steps.map(([label, desc], index) => {
            const Icon = icons[index] ?? icons[0];
            return (
              <button
                key={label}
                type="button"
                className={styles.step}
                ref={(element) => {
                  buttons.current[index] = element;
                }}
                aria-pressed={pinned === index}
                data-active={active === index}
                onKeyDown={(event) => move(event, index)}
                onPointerEnter={() => setHover(index)}
                onPointerLeave={() => setHover(null)}
                onFocus={() => setFocused(index)}
                onBlur={() => setFocused(null)}
                onClick={() => toggle(index)}
              >
                <Icon aria-hidden />
                <span>
                  <strong>{label}</strong>
                  <small>{desc}</small>
                </span>
              </button>
            );
          })}
        </div>
        {children}
      </div>
    </div>
  );
}
