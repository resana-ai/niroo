"use client";

import { PanelReview, type ReviewKey } from "./panel-review";
import { type Device, deviceScene } from "@resana/ui/iso/devices";
import { mountScene, renderScene, VIEW } from "@resana/ui/iso/engine";
import { IsoPicture } from "@resana/ui/iso/picture";
import { useLocale } from "next-intl";
import {
  Maximize2,
  X,
  Braces,
  ChevronDown,
  ArrowUpRight,
  Inbox,
  Store,
  Mic,
  Users,
  CalendarCheck,
} from "lucide-react";
import {
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { useNearby } from "./nearby";
import { chapters } from "./feature-chapters";
import { navigateResources } from "./resource-keys";
import styles from "./hiring-scene.module.css";

const copy = {
  fa: [
    "بگویید دنبال چه همکاری هستید",
    "شغل را با زبان خودتان توضیح دهید. نیرو آگهی را پیش‌نویس می‌کند، از متقاضیان سؤال می‌پرسد و برای هماهنگی مصاحبه کمک می‌کند.",
    "آگهی با تأیید شما منتشر می‌شود",
    ["تعریف شغل", "دربارهٔ کار، حقوق و ساعت‌ها توضیح دهید و متن آگهی را پیش از انتشار بخوانید."],
    ["بررسی متقاضیان", "پاسخ هر نفر و دلیل پیشنهاد نیرو را کنار هم ببینید."],
    ["هماهنگی مصاحبه", "افراد موردنظرتان را انتخاب کنید و زمان‌های پیشنهادی را بررسی کنید."],
  ],
  en: [
    "Tell Niroo who you need to hire",
    "Describe the role in your own words. Niroo drafts the ad, asks candidates about the work and helps you plan interviews.",
    "Review the ad before publication",
    [
      "Describe the role",
      "Answer a few questions about the work, pay and hours. Review the ad before it goes out.",
    ],
    ["Review candidates", "See how each person answered, with reasons for every recommendation."],
    ["Book interviews", "Choose whom to invite and review the proposed schedule."],
  ],
} as const;

const stories = {
  fa: [
    "از گفت‌وگو تا استخدام",
    "محل و ساعت کار را مشخص کنید",
    "بگویید همکار شما کجا، چه ساعتی و با چه مهارتی کار را شروع می‌کند. قبل از انتشار، مبلغ حقوق و شرح وظایف را در پیش‌نویس بررسی کنید.",
    "پاسخ‌ها را خودتان بخوانید",
    "از فهرست منتخب شروع کنید. پاسخ‌های هر متقاضی را با نیازهای شغل مقایسه کنید و تصمیم بگیرید چه کسی به مرحلهٔ بعد می‌رود.",
    "با افراد منتخب گفت‌وگو کنید",
    "زمان مصاحبه را بررسی کنید و بعد از هر جلسه تصمیمتان را ثبت کنید تا تیم بداند در مرحلهٔ بعد چه کاری انجام دهد.",
    "شروع گفت‌وگو",
  ],
  en: [
    "How a conversation becomes a hire",
    "Explain the work in everyday words",
    "Tell Niroo where the shift starts, when it ends and what someone should know on day one. Review the draft and correct the pay, hours or responsibilities before publishing.",
    "Read the answers yourself",
    "A shortlist gives you a place to start. Open an answer to check what an applicant said and compare it with the work you described. You decide who advances.",
    "Meet the people you choose",
    "Pick the people you want to speak with and review interview times. After each conversation, record your decision so everyone following the hire knows what happens next.",
    "Start with a conversation",
  ],
} as const;

const icons = [Mic, Users, CalendarCheck] as const;

// Stable, task-specific models. Their numbered parts keep the existing labels and actions.
const compose = (...devices: [Device, Device, Device]) =>
  deviceScene(devices.map((device, index) => ({ id: String(index), device })));
const scene = compose("broadcast", "agent", "booking");
const panelScenes = {
  niroo_hire: compose("board", "cardfile", "interview"),
  niroo_hires: compose("campus", "agent", "calendar"),
  shafaf_salary: compose("receipt", "compare", "calculator"),
  pipeline_insights: compose("broadcast", "workflow", "report"),
} satisfies Record<ReviewKey, ReturnType<typeof deviceScene>>;
const isStep = (id: string | null): id is string => id !== null && /^[0-2]$/.test(id);
const stations = ["board", "agent", "calendar", "people"] as const;
const guideDevices = ["journal", "approval", "cardfile", "archive"] as const;
export const chaptersPicture = deviceScene(
  guideDevices.map((device, index) => ({ id: String(index), device })),
);
const staffingDevices = ["cardfile", "archive", "people", "calculator"] as const;
export const staffingPicture = deviceScene(
  staffingDevices.map((device, index) => ({ id: String(index + 2), device })),
);
const single = (device: Device) => {
  const scene = deviceScene([device]);
  return { scene, markup: { __html: renderScene(scene) } };
};

export function Station({ index, guide = false }: { index: number; guide?: boolean }) {
  const svg = useRef<SVGSVGElement>(null);
  const nearby = useNearby(svg);
  const devices = guide ? guideDevices : stations;
  const device = devices[index] ?? devices[0];
  const drawing = useMemo(() => (nearby ? single(device) : null), [device, nearby]);
  useEffect(() => {
    if (!svg.current || !drawing) return;
    const mounted = mountScene(svg.current, drawing.scene);
    return () => mounted.destroy();
  }, [drawing]);
  return (
    <svg
      ref={svg}
      aria-hidden
      className="iso-scene"
      viewBox={`0 0 ${VIEW[0]} ${VIEW[1]}`}
      dangerouslySetInnerHTML={drawing?.markup}
    />
  );
}

export function Illustration({
  active,
  onHover,
  onPress,
  children,
  artwork = scene,
}: {
  artwork?: typeof scene;
  active: number;
  onHover?: (step: number | null) => void;
  onPress?: (step: number) => void;
  children?: ReactNode;
}) {
  return (
    <IsoPicture
      scene={artwork}
      active={String(active)}
      onHover={(id) => onHover?.(isStep(id) ? Number(id) : null)}
      onPress={(id) => {
        if (isStep(id)) onPress?.(Number(id));
      }}
    >
      {children}
    </IsoPicture>
  );
}

export function PanelArt({
  initial = 1,
  review,
}: {
  initial?: number;
  review?: ReviewKey | undefined;
}) {
  const artwork = review ? panelScenes[review] : scene;
  const fa = useLocale() === "fa";
  const [, , , ...steps] = copy[fa ? "fa" : "en"];
  const modal = useRef<HTMLDialogElement>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const description = useId();
  const [step, setStep] = useState(initial);
  const [hover, setHover] = useState<number | null>(null);
  const [focus, setFocus] = useState<number | null>(null);
  const active = hover ?? focus ?? step;
  const name = fa ? "نمای بزرگ روند استخدام" : "Explore hiring steps";
  function arrows(event: KeyboardEvent<HTMLElement>) {
    if (
      event.altKey ||
      event.ctrlKey ||
      event.metaKey ||
      event.shiftKey ||
      event.nativeEvent.isComposing
    )
      return;
    if (!modal.current?.open && event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    const forward = fa ? "ArrowLeft" : "ArrowRight";
    const back = fa ? "ArrowRight" : "ArrowLeft";
    const row =
      event.target instanceof HTMLElement && event.target.hasAttribute("data-pin")
        ? "button[data-pin]"
        : "button[aria-pressed]";
    const controls = modal.current?.querySelectorAll<HTMLButtonElement>(row);
    // Tab can put focus on a step other than the selected one.
    const index = controls ? Array.from(controls).findIndex((node) => node === event.target) : -1;
    const start = index >= 0 ? index : step;
    let next: number;
    if (event.key === forward || event.key === "ArrowDown") next = (start + 1) % steps.length;
    else if (event.key === back || event.key === "ArrowUp")
      next = (start + steps.length - 1) % steps.length;
    else if (event.key === "Home") next = 0;
    else if (event.key === "End") next = steps.length - 1;
    else return;
    event.preventDefault();
    setHover(null);
    setStep(next);
    if (modal.current?.open) controls?.[next]?.focus();
  }
  function bindings(index: number) {
    return {
      "aria-controls": description,
      onFocus: () => {
        setHover(null);
        setFocus(index);
      },
      onBlur: () => setFocus(null),
      onPointerEnter: () => setHover(index),
      onPointerLeave: () => setHover(null),
      onClick: () => setStep(index),
    };
  }
  return (
    <div className={styles.mini}>
      <button
        ref={launcher}
        className={styles.enlarge}
        aria-label={name}
        title={name}
        aria-haspopup="dialog"
        type="button"
        onKeyDown={arrows}
        onPointerLeave={() => setHover(null)}
        onClick={() => {
          setStep(active);
          setHover(null);
          modal.current?.showModal();
        }}
      >
        <Illustration artwork={artwork} active={active} onHover={setHover} />
        <Maximize2 size={15} aria-hidden />
      </button>
      <dialog
        className={styles.zoom}
        ref={modal}
        aria-label={name}
        onKeyDown={arrows}
        onClose={() => {
          setHover(null);
          setFocus(null);
          // Native close can restore focus before the queued close event. Leave
          // the user's next control alone if they have already moved on.
          const current = document.activeElement;
          if (
            !modal.current?.open &&
            (!current || current === document.body || modal.current?.contains(current))
          ) {
            launcher.current?.focus({ preventScroll: true });
          }
        }}
      >
        <header>
          <strong>{name}</strong>
          <button
            type="button"
            aria-label={fa ? "بستن" : "Close"}
            onClick={() => modal.current?.close()}
          >
            <X size={20} aria-hidden />
          </button>
        </header>
        <Illustration
          artwork={artwork}
          active={active}
          onHover={setHover}
          onPress={(index) => {
            setFocus(null);
            setStep(index);
          }}
        >
          {steps.map(([label], index) => (
            <button
              key={label}
              type="button"
              className="iso-pin"
              data-pin={index}
              data-near={active === index || undefined}
              aria-current={step === index ? "step" : undefined}
              aria-label={fa ? "نمایش " + label : "Show " + label}
              title={label}
              {...bindings(index)}
            >
              {(index + 1).toLocaleString(fa ? "fa-IR" : "en")}
            </button>
          ))}
        </Illustration>
        <div className={styles.choices}>
          {steps.map(([label], index) => (
            <button key={label} type="button" aria-pressed={step === index} {...bindings(index)}>
              {label}
            </button>
          ))}
        </div>
        <p id={description} aria-live="polite">
          {steps[active]?.[1]}
        </p>
      </dialog>
    </div>
  );
}

export function PanelHeader({
  children,
  initial = 1,
  compact = false,
  review,
  subject,
}: {
  children: ReactNode;
  initial?: 0 | 1 | 2;
  compact?: boolean;
  review?: ReviewKey;
  subject?: string | undefined;
}) {
  return (
    <div className={compact ? [styles.band, styles.compact].join(" ") : styles.band}>
      <div className={styles.actions}>
        {children}
        {review && <PanelReview review={review} subject={subject} />}
      </div>
      <PanelArt key={initial} initial={initial} review={review} />
    </div>
  );
}

type Props = {
  brand: ReactNode;
  controls: ReactNode;
  cta: ReactNode;
  resources: ReactNode;
  locale: string;
  market: string | undefined;
  companionUrls: [string | undefined, string | undefined];
};

export function HiringScene({
  brand,
  controls,
  cta,
  resources,
  locale,
  market,
  companionUrls,
}: Props) {
  const [pinned, setPinned] = useState<number | null>(null);
  const [hover, setHover] = useState<number | null>(null);
  const [focused, setFocused] = useState<number | null>(null);
  const [automatic, setAutomatic] = useState(0);
  const [visible, setVisible] = useState(false);
  const [motion, setMotion] = useState(false);
  const container = useRef<HTMLDivElement>(null);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const selected = hover ?? focused ?? pinned;
  const active = selected ?? automatic;
  const running = visible && motion && selected === null;

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setMotion(!media.matches);
    sync();
    media.addEventListener("change", sync);
    const observer = new IntersectionObserver(([entry]) =>
      setVisible(Boolean(entry?.isIntersecting)),
    );
    if (container.current) observer.observe(container.current);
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

  function toggle(index: number) {
    setPinned((current) => (current === index ? null : index));
  }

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
  const story = stories[fa ? "fa" : "en"];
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
              <Illustration active={active} onHover={setHover} onPress={toggle}>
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
              </Illustration>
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
        <section className={styles.workflow} id="workflow">
          <h2>{story[0]}</h2>
          <article id="feature-0" className={styles.story}>
            <div>
              <h3>{story[1]}</h3>
              <p>{story[2]}</p>
            </div>
            <Station index={0} />
          </article>
          <article id="feature-1" className={styles.story}>
            <div>
              <h3>{story[3]}</h3>
              <p>{story[4]}</p>
            </div>
            <Station index={1} />
          </article>
          <article id="feature-2" className={styles.story}>
            <div>
              <h3>{story[5]}</h3>
              <p>{story[6]}</p>
            </div>
            <Station index={2} />
          </article>
        </section>
        {resources}
        <section className={styles.network} id="network">
          <h2>{fa ? "یک حساب برای محصولات رسانا" : "One account for Resana Hire"}</h2>
          <p>
            {fa
              ? "با همان حساب سازمانی بین ابزارهای فعال تیم جابه‌جا شوید. کادر برای بررسی گروهی رزومه‌ها، فوری برای استخدام شعبه‌ها و نیرو برای استخدام از راه گفت‌وگو طراحی شده‌اند. دسترسی به هر محصول را مدیر سازمان مشخص می‌کند."
              : "Use your organization account to open the tools your team has enabled. Kadr brings interviewers together, Fori coordinates shifts across branches and Niroo guides a small business through a hire. Your organization controls access to each product."}
          </p>
          <nav>
            {companionUrls[0] && (
              <a href={companionUrls[0]}>
                <Inbox aria-hidden />
                {fa ? "کادر" : "Kadr"}
                <ArrowUpRight size={16} aria-hidden />
              </a>
            )}
            {companionUrls[1] && (
              <a href={companionUrls[1]}>
                <Store aria-hidden />
                {fa ? "فوری" : "Fori"}
                <ArrowUpRight size={16} aria-hidden />
              </a>
            )}
            {market && (
              <a href={market}>
                {fa ? "بازار کار" : "Job market"}
                <ArrowUpRight size={16} aria-hidden />
              </a>
            )}
          </nav>
        </section>
        <footer className={styles.closing}>
          <h2>{story[7]}</h2>
          <div className={styles.cta}>{cta}</div>
        </footer>
      </div>
    </div>
  );
}
