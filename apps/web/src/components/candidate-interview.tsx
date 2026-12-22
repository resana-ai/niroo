"use client";

import { Button } from "@resana/ui/button";
import { useToast } from "@resana/ui/toast";
import { CalendarCheck, CalendarClock, Download, MapPin, Phone, Video, X } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useId, useState, useTransition } from "react";
import { interview as act, pick } from "@/lib/actions/candidate";
import { formatDateTime, type Locale } from "@/lib/format";

interface View {
  id: string;
  status: string;
  kind: string;
  starts_at: string | null;
  place: string | null;
  meeting_url: string | null;
  slots: { starts_at: string; ends_at: string }[];
  reschedule_left: number;
}

const ICON = { in_person: MapPin, phone: Phone, video: Video } as const;

export function CandidateInterview({
  token,
  interview,
  ics,
}: {
  token: string;
  interview: View;
  ics: string;
}) {
  const t = useTranslations("me.interview");
  const headingId = useId();
  const locale = useLocale() as Locale;
  const toast = useToast();
  const [view, setView] = useState<View | null>(interview);
  const [pending, start] = useTransition();
  if (!view) return null;
  const Icon = ICON[view.kind as keyof typeof ICON] ?? MapPin;

  function run(work: () => ReturnType<typeof pick>, success: string) {
    start(async () => {
      const result = await work();
      if (result.ok) {
        setView((result.data as View | null) ?? null);
        toast.show(success, { tone: "success" });
      } else {
        toast.show(result.problem.detail ?? result.problem.title ?? t("failed"), {
          tone: "danger",
        });
      }
    });
  }

  return (
    <section
      aria-labelledby={headingId}
      className="animate-rise rounded-card p-5 shadow-soft ring-flow"
    >
      <p id={headingId} className="flex items-center gap-2 text-lg font-bold">
        <CalendarClock className="size-5 text-accent" aria-hidden />
        {view.status === "proposed" ? t("pickTitle") : t("title")}
      </p>
      {view.status === "proposed" ? (
        <>
          <p className="mt-1 text-sm text-muted">{t("pickBody")}</p>
          <ul className="mt-4 grid gap-2 sm:grid-cols-2">
            {view.slots.map((slot, index) => (
              <li key={slot.starts_at}>
                <Button
                  variant="outline"
                  className="w-full justify-start"
                  disabled={pending}
                  onClick={() => run(() => pick(token, index), t("picked"))}
                >
                  <CalendarCheck className="size-4" aria-hidden />
                  {formatDateTime(slot.starts_at, locale)}
                </Button>
              </li>
            ))}
          </ul>
        </>
      ) : (
        <div className="mt-3 flex flex-col gap-2">
          <p className="text-xl font-bold">{formatDateTime(view.starts_at, locale)}</p>
          <p className="flex items-center gap-1.5 text-sm">
            <Icon className="size-4 text-muted" aria-hidden />
            {t(`kinds.${view.kind}`)}
            {view.place ? <span> · {view.place}</span> : null}
          </p>
          {view.meeting_url ? (
            <a
              href={view.meeting_url}
              target="_blank"
              rel="noopener"
              className="latin truncate text-sm font-semibold text-accent hover:underline"
            >
              {view.meeting_url}
            </a>
          ) : null}
          <div className="mt-2 flex flex-wrap gap-2">
            {view.status === "scheduled" ? (
              <Button
                variant="primary"
                loading={pending}
                onClick={() => run(() => act(token, "confirm"), t("confirmed"))}
              >
                {t("confirm")}
              </Button>
            ) : (
              <span className="inline-flex h-11 items-center rounded-control bg-success/10 px-4 text-sm font-semibold text-success-700 dark:text-success">
                {t("isConfirmed")}
              </span>
            )}
            <a
              href={ics}
              className="inline-flex h-11 items-center gap-1.5 rounded-control border border-line px-4 text-sm font-semibold hover:bg-fg/5"
            >
              <Download className="size-4" aria-hidden />
              {t("calendar")}
            </a>
            {view.reschedule_left > 0 ? (
              <Button
                variant="ghost"
                disabled={pending}
                onClick={() => run(() => act(token, "reschedule"), t("rescheduled"))}
              >
                <CalendarClock aria-hidden />
                {t("reschedule", { count: view.reschedule_left })}
              </Button>
            ) : null}
            <Button
              variant="ghost"
              className="text-red-copper-700 dark:text-red-copper"
              disabled={pending}
              onClick={() => run(() => act(token, "cancel"), t("cancelled"))}
            >
              <X aria-hidden />
              {t("cancel")}
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}
