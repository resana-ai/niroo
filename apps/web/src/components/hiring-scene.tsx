"use client";

import type { Device } from "@resana/ui/iso/devices";
import { IsoPicture } from "@resana/ui/iso/picture";
import { Maximize2, X } from "lucide-react";
import { useLocale } from "next-intl";
import { useId, useMemo, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { compose, copy, isStep } from "./hiring-art";
import { PanelReview, type ReviewKey } from "./panel-review";
import styles from "./hiring-panel.module.css";

const panels: Record<ReviewKey, [Device, Device, Device]> = {
  niroo_hire: ["board", "cardfile", "interview"],
  niroo_hires: ["campus", "agent", "calendar"],
  shafaf_salary: ["receipt", "compare", "calculator"],
  pipeline_insights: ["broadcast", "workflow", "report"],
};

function Illustration({
  active,
  onHover,
  onPress,
  children,
  artwork,
}: {
  artwork: ReturnType<typeof compose>;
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
  const artwork = useMemo(
    () => (review ? compose(...panels[review]) : compose("broadcast", "agent", "booking")),
    [review],
  );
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
