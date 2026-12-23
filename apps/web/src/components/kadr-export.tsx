"use client";

import { ArrowUpRight, FilePlus2 } from "lucide-react";
import { useState, useTransition } from "react";
import { createKadr, previewKadr } from "@/lib/actions/owner";
import type { components } from "@/lib/api/schema";

type Draft = components["schemas"]["DraftReview"];
type Receipt = components["schemas"]["Receipt"];
const primary =
  "inline-flex min-h-10 items-center gap-2 rounded-control bg-ink-950 px-4 text-sm font-semibold text-white disabled:opacity-50 dark:bg-white dark:text-ink-950";

export function KadrExport({
  hireId,
  origin,
  fa: initialFa,
}: {
  hireId: string;
  origin: string;
  fa: boolean;
}) {
  const [fa, setFa] = useState(initialFa);
  const [review, setReview] = useState<Draft | null>(null);
  const [receipt, setReceipt] = useState<Receipt | null>(null);
  const [error, setError] = useState("");
  const [busy, start] = useTransition();
  const t = (en: string, persian: string) => (fa ? persian : en);

  function failed(status?: number) {
    setReview(null);
    if (status === 412)
      setError(
        t("The project changed. Review it again.", "پروژه تغییر کرده است. دوباره بررسی کنید."),
      );
    else if (status === 422)
      setError(
        t(
          "Check the role and city. Leave out links and contact details.",
          "عنوان شغل و شهر را بدون لینک و اطلاعات تماس وارد کنید.",
        ),
      );
    else if (status === 403 || status === 409)
      setError(
        t(
          "Check open positions, your permissions and the Kadr connection.",
          "ببینید پروژه جای خالی دارد، شما اجازه‌ی این کار را دارید و کادر وصل است.",
        ),
      );
    else
      setError(
        t(
          "We could not verify the draft. You can safely retry.",
          "مطمئن نیستیم پیش‌نویس ساخته شده باشد. می‌توانید بدون ساخت نسخه‌ی تکراری دوباره امتحان کنید.",
        ),
      );
  }

  function submit() {
    setError("");
    start(async () => {
      try {
        if (review) {
          const result = await createKadr(hireId, review);
          if (!result.ok) return failed(result.problem.status);
          setReceipt(result.data);
          setReview(null);
        } else {
          const result = await previewKadr(hireId);
          if (!result.ok) return failed(result.problem.status);
          setReview(result.data);
        }
      } catch {
        failed();
      }
    });
  }

  return (
    <section
      dir={fa ? "rtl" : "ltr"}
      lang={fa ? "fa" : "en"}
      aria-label={t("Kadr draft", "پیش‌نویس کادر")}
      aria-busy={busy}
      className="mb-4 border-y border-line py-4 text-sm"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2 font-semibold">
          <FilePlus2 aria-hidden className="size-4" />
          {t("Continue in Kadr", "ادامه در کادر")}
          <button
            type="button"
            lang={fa ? "en" : "fa"}
            aria-label={fa ? "English" : "فارسی"}
            disabled={busy}
            onClick={() => {
              setFa(!fa);
              setError("");
            }}
            className="min-h-9 px-2 text-xs text-muted underline underline-offset-4"
          >
            <span dir="ltr">{fa ? "EN" : "FA"}</span>
          </button>
        </div>
        {receipt ? (
          <a
            className={primary}
            referrerPolicy="no-referrer"
            href={origin + (fa ? "/fa" : "") + "/jobs/" + receipt.job_id}
          >
            {t("Open in Kadr", "باز کردن در کادر")}
            <ArrowUpRight className="size-4" aria-hidden />
          </a>
        ) : !review ? (
          <button
            type="button"
            onClick={submit}
            disabled={busy}
            className="min-h-10 rounded-control border border-line px-4 font-semibold"
          >
            {t("Review Kadr draft", "بررسی پیش‌نویس کادر")}
          </button>
        ) : null}
      </div>
      {error ? (
        <p role="alert" className="mt-3">
          {error}
        </p>
      ) : null}
      {receipt ? (
        <p role="status" className="mt-2 text-muted">
          {receipt.duplicate
            ? t(
                "This project is already linked. The existing job was left unchanged.",
                "این پروژه قبلاً به کادر رفته است. آگهی قبلی تغییر نکرد.",
              )
            : t(
                "Private draft created. No applications were transferred.",
                "پیش‌نویس خصوصی ساخته شد. هیچ درخواستی منتقل نشد.",
              )}
        </p>
      ) : null}
      {review ? (
        <div className="mt-3 space-y-4">
          <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              [t("Role", "عنوان شغل"), review.title],
              [t("City", "شهر"), review.city ?? "—"],
              [t("Open positions", "جای خالی"), review.headcount.toLocaleString(fa ? "fa" : "en")],
              [
                t("Schedule", "نوع همکاری"),
                review.employment_type === "part_time"
                  ? t("Part-time", "پاره‌وقت")
                  : t("Full-time", "تمام‌وقت"),
              ],
              ...(review.salary_min || review.salary_max
                ? [
                    [
                      review.show_salary
                        ? t("Monthly pay (toman, shown in the ad)", "حقوق ماهانه (تومان، در آگهی)")
                        : t("Monthly pay (toman, private)", "حقوق ماهانه (تومان، خصوصی)"),
                      [...new Set([review.salary_min, review.salary_max])]
                        .filter((rial): rial is number => Boolean(rial))
                        .map((rial) => Math.round(rial / 10).toLocaleString(fa ? "fa" : "en"))
                        .join(" – "),
                    ],
                  ]
                : []),
            ].map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs text-muted">{label}</dt>
                <dd className="mt-1 break-words font-medium">
                  <bdi>{value}</bdi>
                </dd>
              </div>
            ))}
          </dl>
          <p className="text-muted">
            {t("Destination organization", "سازمان مقصد")}{" "}
            <bdi className="break-all">{review.org_id}</bdi>
          </p>
          <p>
            {t(
              "Only these job details are copied. No applications, messages or publication. Your Niroo project stays here.",
              "فقط مشخصات شغل کپی می‌شود. درخواستی منتقل، پیامی ارسال و آگهی منتشر نمی‌شود. پروژه در نیرو باقی می‌ماند.",
            )}
          </p>
          <div className="flex flex-wrap gap-4">
            <button type="button" onClick={submit} className={primary} disabled={busy}>
              {t("Create private draft", "ساخت پیش‌نویس خصوصی")}
            </button>
            <button type="button" onClick={() => setReview(null)} disabled={busy}>
              {t("Cancel", "انصراف")}
            </button>
          </div>
        </div>
      ) : null}
    </section>
  );
}
