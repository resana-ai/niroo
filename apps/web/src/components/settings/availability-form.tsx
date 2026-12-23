"use client";

import { Button } from "@resana/ui/button";
import { Field, Input, Select } from "@resana/ui/field";
import { useToast } from "@resana/ui/toast";
import { CalendarClock, Plus, Sparkles, Trash2, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type FormEvent, useEffect, useRef, useState, useTransition } from "react";
import { DateField, TimeField, todayInTehran } from "@/components/date-time";
import { Panel } from "@/components/settings/panel";
import { readAvailability, saveAvailability } from "@/lib/actions/settings";
import type { Problem } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";
import { formatDate, formatHours, formatNumber, type Locale } from "@/lib/format";

type Availability = components["schemas"]["AvailabilityOut"];
type Slot = components["schemas"]["WeeklySlotIO"];

const WEEK = [0, 1, 2, 3, 4, 5, 6] as const;
const SESSIONS = [15, 20, 30, 45, 60] as const;
const GAPS = [0, 5, 10, 15, 30] as const;
const options = (common: readonly number[], value: number) =>
  common.includes(value) ? common : [...common, value].sort((a, b) => a - b);

export function AvailabilityForm({ initial }: { initial: Availability }) {
  const t = useTranslations("settings.availability");
  const days = useTranslations("weekdays");
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [saved, setSaved] = useState(initial);
  const [draft, setDraft] = useState(initial);
  const [text, setText] = useState("");
  const [preview, setPreview] = useState<Availability | null>(null);
  const [problem, setProblem] = useState<Problem | null>(null);
  const [pending, run] = useTransition();
  const dirty = saved !== draft;
  const stale = problem?.status === 412;
  const alert = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (problem) alert.current?.scrollIntoView?.({ block: "nearest" });
  }, [problem]);
  const frozen = pending || stale;
  const slots = draft.weekly_slots;

  function edit(change: Partial<Availability>) {
    setProblem(null);
    setDraft((current) => ({ ...current, ...change }));
  }

  function understand(event: FormEvent) {
    event.preventDefault();
    if (!text.trim() || dirty || frozen) return;
    setProblem(null);
    setPreview(null);
    run(async () => {
      const result = await readAvailability(text, saved.version);
      if (result.ok) setPreview(result.data);
      else setProblem(result.problem);
    });
  }

  function save(plan: Availability) {
    if (frozen) return;
    setProblem(null);
    run(async () => {
      const result = await saveAvailability({
        weekly_slots: plan.weekly_slots,
        exceptions: plan.exceptions,
        session_minutes: plan.session_minutes,
        gap_minutes: plan.gap_minutes,
        expected_version: plan.version,
      });
      if (!result.ok) {
        setProblem(result.problem);
        return;
      }
      setSaved(result.data);
      setDraft(result.data);
      setPreview(null);
      if (plan === preview) setText("");
      toast.show(t("saved"), { tone: "success" });
    });
  }

  function describe(plan: Availability) {
    const hours = plan.weekly_slots.map(
      (slot) => `${days(String(slot.weekday))} ${formatHours(slot.start, slot.end, locale)}`,
    );
    if (plan.exceptions.length) {
      const dates = plan.exceptions.map((day) => formatDate(day, locale, true));
      hours.push(t("excluded", { dates: dates.join(locale === "fa" ? "، " : ", ") }));
    }
    return hours.join(" · ");
  }

  const update = (index: number, patch: Partial<Slot>) =>
    edit({ weekly_slots: slots.map((slot, i) => (i === index ? { ...slot, ...patch } : slot)) });

  const issue = problem && (
    <div
      ref={alert}
      role="alert"
      className="mt-3 flex w-full scroll-mb-28 scroll-mt-20 flex-wrap items-center justify-between gap-3 border-t border-line pt-3 text-sm"
    >
      <p>
        {stale ? t("stale") : problem.status === 422 ? t("invalid") : problem.detail || t("failed")}
      </p>
      {stale ? (
        <Button variant="outline" onClick={() => window.location.reload()}>
          {t("reload")}
        </Button>
      ) : null}
    </div>
  );

  return (
    <div className="flex min-w-0 flex-col gap-6">
      <Panel icon={<Sparkles aria-hidden />} title={t("sayTitle")} description={t("sayBody")}>
        <form onSubmit={understand} className="flex flex-col gap-3 sm:flex-row">
          <label htmlFor="availability-text" className="sr-only">
            {t("sayTitle")}
          </label>
          <Input
            id="availability-text"
            value={text}
            disabled={frozen}
            maxLength={300}
            onChange={(event) => {
              setText(event.target.value);
              setPreview(null);
              setProblem(null);
            }}
            placeholder={t("sayPlaceholder")}
            className="min-h-11 min-w-0 sm:flex-1"
          />
          <Button
            type="submit"
            variant="solid"
            loading={pending && !preview && !dirty}
            disabled={dirty || frozen || !text.trim()}
          >
            <Sparkles className="size-4" aria-hidden />
            {t("understand")}
          </Button>
        </form>
        {dirty ? <p className="mt-2 text-sm text-muted">{t("unsaved")}</p> : null}
        {preview ? (
          <div className="mt-4 rounded-card border border-line bg-raised p-4" role="status">
            <p className="font-semibold">{t("understood")}</p>
            <p className="mt-1 leading-8">{describe(preview)}</p>
            <bdi dir="ltr" className="text-sm text-muted">
              {preview.timezone}
            </bdi>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button
                variant="primary"
                loading={pending}
                disabled={frozen}
                onClick={() => save(preview)}
              >
                {t("confirm")}
              </Button>
              <Button
                variant="ghost"
                disabled={frozen}
                onClick={() => {
                  setPreview(null);
                  setProblem(null);
                }}
              >
                <X aria-hidden />
                {t("notRight")}
              </Button>
            </div>
          </div>
        ) : null}
        {!dirty ? issue : null}
      </Panel>
      <Panel
        icon={<CalendarClock aria-hidden />}
        title={t("gridTitle")}
        description={
          <>
            {saved.weekly_slots.length ? t("current", { summary: describe(saved) }) : t("none")}
            {" · "}
            <bdi dir="ltr">{saved.timezone}</bdi>
          </>
        }
        footer={
          <>
            {dirty ? issue : null}
            {dirty ? (
              <Button
                variant="ghost"
                disabled={frozen}
                onClick={() => {
                  setDraft(saved);
                  setProblem(null);
                }}
              >
                {t("discard")}
              </Button>
            ) : null}
            <Button
              variant="primary"
              disabled={frozen || !dirty}
              loading={pending && dirty}
              onClick={() => save(draft)}
            >
              {t("save")}
            </Button>
          </>
        }
      >
        <fieldset className="@container min-w-0" disabled={frozen || !!preview}>
          <legend className="sr-only">{t("gridTitle")}</legend>
          <ul className="flex flex-col gap-4">
            {slots.map((slot, index) => (
              <li
                key={index}
                className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-end gap-3 border-b border-line pb-4 @2xl:grid-cols-[minmax(0,1fr)_10rem_10rem_auto]"
              >
                <label className="flex min-w-0 flex-col gap-1 text-sm">
                  {t("day")}
                  <Select
                    aria-label={t("day")}
                    value={slot.weekday}
                    onChange={(event) => update(index, { weekday: Number(event.target.value) })}
                  >
                    {WEEK.map((day) => (
                      <option key={day} value={day}>
                        {days(String(day))}
                      </option>
                    ))}
                  </Select>
                </label>
                <Button
                  variant="ghost"
                  size="icon"
                  className="@2xl:order-last"
                  aria-label={t("removeDay", { day: days(String(slot.weekday)) })}
                  onClick={() => edit({ weekly_slots: slots.filter((_, i) => i !== index) })}
                >
                  <Trash2 className="size-4" aria-hidden />
                </Button>
                {(["start", "end"] as const).map((field) => (
                  <div key={field} className="col-span-2 min-w-0 @2xl:col-span-1">
                    <p className="mb-1 text-sm">{field === "start" ? t("from") : t("to")}</p>
                    <TimeField
                      aria-label={field === "start" ? t("from") : t("to")}
                      value={slot[field]}
                      onChange={(value) => update(index, { [field]: value })}
                    />
                  </div>
                ))}
              </li>
            ))}
          </ul>
          <Button
            variant="outline"
            className="mt-3"
            onClick={() =>
              edit({
                weekly_slots: [
                  ...slots,
                  {
                    weekday: ((slots.at(-1)?.weekday ?? -1) + 1) % 7,
                    start: "16:00",
                    end: "19:00",
                  },
                ],
              })
            }
          >
            <Plus className="size-4" aria-hidden />
            {t("add")}
          </Button>
          <div className="mt-6 grid gap-4 border-t border-line pt-5 @lg:grid-cols-2">
            <Field label={t("session")}>
              {(props) => (
                <Select
                  {...props}
                  value={draft.session_minutes}
                  onChange={(event) => edit({ session_minutes: Number(event.target.value) })}
                >
                  {options(SESSIONS, draft.session_minutes).map((minutes) => (
                    <option key={minutes} value={minutes}>
                      {t("minutes", { count: formatNumber(minutes, locale) })}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field label={t("gap")}>
              {(props) => (
                <Select
                  {...props}
                  value={draft.gap_minutes}
                  onChange={(event) => edit({ gap_minutes: Number(event.target.value) })}
                >
                  {options(GAPS, draft.gap_minutes).map((minutes) => (
                    <option key={minutes} value={minutes}>
                      {minutes
                        ? t("minutes", { count: formatNumber(minutes, locale) })
                        : t("noGap")}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </div>
          <div className="mt-6 border-t border-line pt-5">
            <Field label={t("addException")} hint={t("exceptionHint")}>
              {(props) => (
                <DateField
                  {...props}
                  value=""
                  min={todayInTehran()}
                  onChange={(day) =>
                    edit({ exceptions: [...new Set([...draft.exceptions, day])].sort() })
                  }
                />
              )}
            </Field>
            <ul className="mt-2 flex flex-col gap-1">
              {draft.exceptions.map((day) => (
                <li key={day} className="flex items-center justify-between gap-2 text-sm">
                  <time dateTime={day}>{formatDate(day, locale, true)}</time>
                  <Button
                    size="icon"
                    variant="ghost"
                    aria-label={t("removeDay", { day: formatDate(day, locale, true) })}
                    onClick={() =>
                      edit({ exceptions: draft.exceptions.filter((item) => item !== day) })
                    }
                  >
                    <X aria-hidden />
                  </Button>
                </li>
              ))}
            </ul>
          </div>
        </fieldset>
      </Panel>
    </div>
  );
}
