"use client";

import { Input, Select } from "@resana/ui/field";
import { CalendarDays, ChevronLeft, ChevronRight } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useEffect, useId, useMemo, useRef, useState } from "react";

const HOURS = Array.from({ length: 24 }, (_, i) => String(i).padStart(2, "0"));
const MINUTES = Array.from({ length: 12 }, (_, i) => String(i * 5).padStart(2, "0"));

interface Wiring {
  id?: string;
  "aria-label"?: string;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
}

interface Control extends Wiring {
  value: string;
  onChange: (value: string) => void;
}

const DAY = 86_400_000;
const iso = (utc: number) => new Date(utc).toISOString().slice(0, 10);
const weekday = (utc: number) => (new Date(utc).getUTCDay() + 1) % 7;

export function todayInTehran() {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Tehran" }).format(new Date());
}

// The API stores a civil day, never an instant. Calendar conversion uses the same
// UTC midnight throughout, including when a user's browser has a different zone.
function calendar(value: string, fa: boolean) {
  const language = fa ? "fa-IR-u-ca-persian" : "en-GB-u-ca-gregory";
  const utc = Date.parse(value + "T00:00:00Z");
  const numeric = new Intl.DateTimeFormat(language, {
    day: "numeric",
    numberingSystem: "latn",
    timeZone: "UTC",
  });
  const first = utc - (Number(numeric.format(utc)) - 1) * DAY;
  let length = 28;
  while (length < 31 && numeric.format(first + length * DAY) !== "1") length++;
  const heading = new Intl.DateTimeFormat(language, {
    timeZone: "UTC",
    month: "long",
    year: "numeric",
  }).formatToParts(first);
  const title = ["month", "year"]
    .map((key) => heading.find((part) => part.type === key)?.value)
    .join(" ");
  const longDate = new Intl.DateTimeFormat(language, {
    timeZone: "UTC",
    weekday: "short",
    day: "numeric",
    month: "long",
    year: "numeric",
  });
  const count = new Intl.NumberFormat(language);
  return {
    title,
    previous: iso(first - DAY),
    next: iso(first + length * DAY),
    first: weekday(first),
    days: Array.from({ length }, (_, i) => iso(first + i * DAY)),
    formatted: (day: string) => longDate.format(new Date(day + "T00:00:00Z")),
    number: (day: number) => count.format(day),
  };
}

/** A Persian or Gregorian month with a Saturday-first week. All values are ISO dates. */
export function DateField({ value, onChange, min, ...wiring }: Control & { min?: string }) {
  const t = useTranslations("dateTime");
  const fa = useLocale() === "fa";
  const today = todayInTehran();
  const initial = value || (min && min > today ? min : today);
  const [open, setOpen] = useState(false);
  const [view, setView] = useState(initial);
  const month = useMemo(() => calendar(view, fa), [view, fa]);
  const weekdays = fa
    ? ["ش", "ی", "د", "س", "چ", "پ", "ج"]
    : ["Sa", "Su", "Mo", "Tu", "We", "Th", "Fr"];
  const box = useRef<HTMLDivElement>(null);
  const calendarId = useId();

  function toggle(show: boolean) {
    if (show) setView(initial);
    else box.current?.querySelector("input")?.focus();
    setOpen(show);
  }

  useEffect(() => {
    if (!open) return;
    const outside = (event: MouseEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", outside);
    return () => document.removeEventListener("mousedown", outside);
  }, [open]);

  return (
    <div
      ref={box}
      onKeyDown={(event) => {
        if (event.key !== "Escape" || !open) return;
        event.preventDefault();
        event.stopPropagation();
        toggle(false);
      }}
    >
      <div className="relative">
        <Input
          {...wiring}
          readOnly
          role="combobox"
          aria-haspopup="dialog"
          aria-expanded={open}
          aria-controls={open ? calendarId : undefined}
          className="cursor-pointer pe-10"
          placeholder={t("pick")}
          value={value ? month.formatted(value) : ""}
          onClick={() => toggle(!open)}
          onKeyDown={(event) => {
            if (!["Enter", " ", "ArrowDown"].includes(event.key)) return;
            event.preventDefault();
            toggle(true);
          }}
        />
        <CalendarDays
          aria-hidden
          className="pointer-events-none absolute end-3 top-1/2 size-4 -translate-y-1/2 text-muted"
        />
      </div>
      {open ? (
        <div
          role="dialog"
          id={calendarId}
          aria-label={t("pick")}
          className="mt-2 w-full max-w-xs rounded-card border border-line bg-surface p-3"
        >
          <div className="mb-2 flex items-center justify-between">
            <button
              type="button"
              aria-label={t("previous")}
              onClick={() => setView(month.previous)}
              className="grid size-9 place-items-center rounded-control hover:bg-fg/5"
            >
              <ChevronLeft className="size-4 rtl:rotate-180" aria-hidden />
            </button>
            <span aria-live="polite" className="text-sm font-bold">
              {month.title}
            </span>
            <button
              type="button"
              aria-label={t("next")}
              onClick={() => setView(month.next)}
              className="grid size-9 place-items-center rounded-control hover:bg-fg/5"
            >
              <ChevronRight className="size-4 rtl:rotate-180" aria-hidden />
            </button>
          </div>
          <div className="grid grid-cols-7 gap-1 text-center text-sm">
            {weekdays.map((day) => (
              <span key={day} aria-hidden className="py-1 text-xs text-muted">
                {day}
              </span>
            ))}
            {Array.from({ length: month.first }, (_, i) => (
              <span key={`blank-${i}`} />
            ))}
            {month.days.map((day, index) => (
              <button
                key={day}
                type="button"
                aria-label={month.formatted(day)}
                aria-pressed={day === value}
                aria-current={day === today ? "date" : undefined}
                disabled={Boolean(min && day < min)}
                onClick={() => {
                  onChange(day);
                  toggle(false);
                }}
                className="grid h-9 place-items-center rounded-control tabular-nums hover:bg-fg/5 disabled:opacity-35 aria-pressed:bg-fg aria-pressed:text-bg aria-[current=date]:ring-1 aria-[current=date]:ring-line"
              >
                {month.number(index + 1)}
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

/** A 24-hour time (HH:MM) in five-minute steps. */
export function TimeField({ value, onChange, "aria-label": label, ...wiring }: Control) {
  const t = useTranslations("dateTime");
  const fa = useLocale() === "fa";
  const digits = (text: string) =>
    fa ? text.replace(/\d/g, (d) => "۰۱۲۳۴۵۶۷۸۹".charAt(Number(d))) : text;
  const [hour = "", minute = ""] = value.split(":");
  const minutes = minute && !MINUTES.includes(minute) ? [...MINUTES, minute].sort() : MINUTES;
  const named = (part: string) => (label ? `${label}, ${part}` : undefined);
  return (
    <div
      dir="ltr"
      className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-1"
    >
      <Select
        {...wiring}
        aria-label={named(t("hour"))}
        title={t("hour")}
        value={hour}
        onChange={(event) => onChange(`${event.target.value}:${minute || "00"}`)}
      >
        {hour ? null : <option value="">—</option>}
        {HOURS.map((h) => (
          <option key={h} value={h}>
            {digits(h)}
          </option>
        ))}
      </Select>
      <span aria-hidden className="text-muted">
        :
      </span>
      <Select
        aria-label={named(t("minute")) ?? t("minute")}
        disabled={!hour}
        value={minute}
        onChange={(event) => onChange(`${hour}:${event.target.value}`)}
      >
        {minute ? null : <option value="">—</option>}
        {minutes.map((m) => (
          <option key={m} value={m}>
            {digits(m)}
          </option>
        ))}
      </Select>
    </div>
  );
}
