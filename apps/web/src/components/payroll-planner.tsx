"use client";

import { Calculator, ChartNoAxesCombined, MapPin, RefreshCw, UsersRound } from "lucide-react";
import { useState, useTransition } from "react";
import { checkSalary } from "@/lib/actions/owner";
import type { Hire } from "@/lib/api/types";
import { formatNumber, formatRange } from "@/lib/format";
import { exactToman } from "@/lib/workforce";
import { payrollEstimate } from "@/lib/payroll";
import { ProjectSelect } from "./project-select";
import { Link } from "@/i18n/navigation";

type Role = Pick<
  Hire,
  "id" | "role_title" | "city" | "manager" | "salary" | "headcount" | "hired_count"
>;
type Response = Awaited<ReturnType<typeof checkSalary>>;

function Scenario({ role, fa, canPlan }: { role: Role; fa: boolean; canPlan: boolean }) {
  const locale = fa ? "fa" : "en";
  const t = (en: string, ir: string) => (fa ? ir : en);
  const amount = (rial: number) => exactToman(rial, locale);
  const [annual, setAnnual] = useState(false);
  const [benefits, setBenefits] = useState("0");
  const open = Math.max(0, role.headcount - role.hired_count);
  const [wage, setWage] = useState(role.salary.min ? String(role.salary.min / 10) : "");
  const [market, setMarket] = useState<Response | null>(null);
  const [pending, start] = useTransition();
  const [error, setError] = useState(false);
  const estimate = payrollEstimate(wage, benefits, open, annual);
  return (
    <>
      <div className="salary-location">
        <span>
          <MapPin />
          {role.city || t("Location pending", "محل کار مشخص نشده")}
        </span>
        <span>
          <UsersRound />
          {fa
            ? `${formatNumber(open, locale)} ظرفیت خالی از ${formatNumber(role.headcount, locale)}`
            : `${open} of ${role.headcount} ${role.headcount === 1 ? "position" : "positions"} open`}
        </span>
      </div>
      <label>
        {t("Monthly pay per person · toman", "حقوق ماهانه هر نفر · تومان")}
        <input
          name="monthly-pay"
          inputMode="decimal"
          dir="auto"
          value={wage}
          maxLength={17}
          placeholder={t("Enter monthly pay", "حقوق ماهانه را وارد کنید")}
          onChange={(e) => setWage(e.target.value)}
        />
      </label>
      <label>
        {t("Monthly benefits per person · toman", "مزایای ماهانه هر نفر · تومان")}
        <input
          name="monthly-benefits"
          inputMode="decimal"
          dir="auto"
          value={benefits}
          maxLength={17}
          onChange={(e) => setBenefits(e.target.value)}
        />
      </label>
      {wage && !estimate ? (
        <p role="alert">
          {t(
            "Check pay and benefits. Use positive pay and at most one decimal place.",
            "حقوق باید مثبت و مزایا صفر یا بیشتر باشد. حداکثر یک رقم اعشار وارد کنید.",
          )}
        </p>
      ) : null}
      <div
        role="group"
        aria-label={t("Estimate period", "دوره برآورد")}
        className="grid grid-cols-2 gap-1 rounded-control border border-line p-1"
      >
        {[false, true].map((year) => (
          <button
            type="button"
            key={String(year)}
            aria-pressed={annual === year}
            onClick={() => setAnnual(year)}
            className="rounded-control px-3 py-2 font-semibold aria-pressed:bg-fg aria-pressed:text-bg"
          >
            {year ? t("Annual", "سالانه") : t("Monthly", "ماهانه")}
          </button>
        ))}
      </div>
      <output aria-live="polite">
        {estimate ? amount(estimate.total) : "—"}
        {estimate ? (
          <>
            <small>
              {t("Base pay", "حقوق پایه")} · {amount(estimate.salary)}
            </small>
            <small>
              {t("Benefits", "مزایا")} · {amount(estimate.allowances)}
            </small>
            <small>
              {fa
                ? `${formatNumber(open, locale)} نفر × ${formatNumber(estimate.months, locale)} ماه، بدون مالیات و هزینه‌های دیگر`
                : `${open} open × ${estimate.months} ${annual ? "months" : "month"}, excluding taxes and other costs`}
            </small>
          </>
        ) : null}
      </output>
      <div className="pay-actions">
        <button
          disabled={pending}
          type="button"
          onClick={() =>
            start(async () => {
              setError(false);
              try {
                setMarket(await checkSalary(role.id));
              } catch {
                setError(true);
              }
            })
          }
        >
          {pending ? <RefreshCw className="animate-spin" /> : <ChartNoAxesCombined />}
          {pending ? t("Checking…", "در حال بررسی…") : t("Check market pay", "بررسی حقوق بازار")}
        </button>
        <Link href={"/hires/" + role.id}>{t("Open hire", "مشاهده پروژه")}</Link>
      </div>
      {canPlan ? (
        <Link
          className="inline-flex min-h-11 items-center underline"
          href={"/workforce?mode=new&hire_id=" + role.id}
        >
          {t("Plan all seats for this project", "برنامه‌ریزی کل ظرفیت این پروژه")}
        </Link>
      ) : null}
      <div aria-live="polite">
        {error || market?.ok === false ? (
          <p role="alert">
            {t(
              "Pay data is unavailable. Please try again.",
              "اطلاعات حقوق در دسترس نیست. دوباره تلاش کنید.",
            )}
          </p>
        ) : market?.ok ? (
          <div className="market-result">
            <strong>
              {market.data.sufficient
                ? formatRange(market.data.min, market.data.max, locale) + t(" per month", " در ماه")
                : t(
                    "Too few comparable ads to quote a range",
                    "برای تعیین بازه حقوق به آگهی‌های مشابه بیشتری نیاز است",
                  )}
            </strong>
            <span>
              {market.data.source
                .replaceAll("_", " ")
                .replace(/^resana/i, "Resana")
                .replace(/^niroo/i, "Niroo")}{" "}
              · {formatNumber(market.data.sample_size, locale)} {t("ads", "آگهی")} ·{" "}
              {formatNumber(market.data.window_days, locale)} {t("days", "روز")}
              {market.data.place ? " · " + market.data.place : ""}
            </span>
            {market.data.sufficient && market.data.min && market.data.max ? (
              <button
                type="button"
                onClick={() =>
                  setWage(
                    String(Math.round(((market.data.min ?? 0) + (market.data.max ?? 0)) / 20)),
                  )
                }
              >
                {t("Use midpoint in estimate", "استفاده از میانگین بازه")}
              </button>
            ) : null}
          </div>
        ) : (
          <small>
            {t(
              "Local estimate only. The ad and approvals stay unchanged.",
              "این برآورد موقت است و آگهی یا تأییدها را تغییر نمی‌دهد.",
            )}
          </small>
        )}
      </div>
    </>
  );
}

export function PayrollPlanner({
  roles,
  fa = false,
  canPlan = false,
}: {
  roles: Role[];
  fa?: boolean;
  canPlan?: boolean;
}) {
  const [selected, setSelected] = useState(roles[0]?.id);
  const role = roles.find((item) => item.id === selected) ?? roles[0];
  if (!role) return null;
  return (
    <section className="payroll">
      <h2>
        <Calculator /> {fa ? "بودجه استخدام" : "Hiring budget"}
      </h2>
      <ProjectSelect
        fa={fa}
        label={fa ? "انتخاب پروژه استخدام" : "Choose a hiring project"}
        items={roles.map((item) => ({
          value: item.id,
          label: [
            item.role_title || (fa ? "بدون عنوان" : "Untitled role"),
            item.city,
            item.manager?.name,
          ]
            .filter(Boolean)
            .join(" · "),
        }))}
        value={role.id}
        choose={setSelected}
      />
      <Scenario key={role.id} role={role} fa={fa} canPlan={canPlan} />
    </section>
  );
}
