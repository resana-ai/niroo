import { ArrowUpRight } from "lucide-react";
import type { components } from "@/lib/api/schema";

type Status = components["schemas"]["KadrStatus"];

const JOB: Record<string, [string, string]> = {
  draft: ["Draft", "پیش‌نویس"],
  pending_approval: ["Waiting for approval", "در انتظار تأیید"],
  open: ["Open", "باز"],
  paused: ["Paused", "متوقف"],
  closed: ["Closed", "بسته"],
  filled: ["Filled", "تکمیل شد"],
  archived: ["Archived", "بایگانی شد"],
};

/** Counts from the Kadr job made from this project. Kadr sends no names or notes. */
export function KadrProgress({
  status,
  origin,
  fa,
}: {
  status: Status;
  origin: string;
  fa: boolean;
}) {
  const t = (en: string, persian: string) => (fa ? persian : en);
  if (!status.available)
    return (
      <p role="status" className="mb-4 border-y border-line py-4 text-sm text-muted">
        {t(
          "Kadr did not answer, so its progress is not shown. This page asks again each time you open it.",
          "کادر جواب نداد. صفحه را دوباره باز کنید تا باز هم بپرسیم.",
        )}
      </p>
    );
  if (!status.job_id) return null;
  const lang = fa ? "fa" : "en";
  const state = JOB[status.status ?? ""];
  const numbers: [string, number][] = [
    [t("Applications", "درخواست‌ها"), status.applications],
    [t("Interviewing", "در مصاحبه"), status.interviewing],
    [t("Offer stage", "مرحله‌ی پیشنهاد"), status.offers],
    [t("Hired", "استخدام‌شده"), status.hired],
  ];
  return (
    <section
      dir={fa ? "rtl" : "ltr"}
      lang={lang}
      aria-label={t("Progress in Kadr", "پیشرفت در کادر")}
      className="mb-4 border-y border-line py-4 text-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="font-semibold">
          {t("In Kadr", "در کادر")}
          {state ? <span className="ms-2 font-normal text-muted">{state[fa ? 1 : 0]}</span> : null}
        </p>
        <a
          className="inline-flex min-h-10 items-center gap-2 underline underline-offset-4"
          referrerPolicy="no-referrer"
          href={origin + (fa ? "/fa" : "") + "/jobs/" + status.job_id}
        >
          {t("Open in Kadr", "باز کردن در کادر")}
          <ArrowUpRight className="size-4" aria-hidden />
        </a>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
        {numbers.map(([label, value]) => (
          <div key={label}>
            <dt className="text-xs text-muted">{label}</dt>
            <dd className="mt-1 font-medium tabular-nums">{value.toLocaleString(lang)}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
