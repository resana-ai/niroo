"use client";

import {
  ArrowUpRight,
  BriefcaseBusiness,
  Check,
  ChevronsUpDown,
  CircleAlert,
  Filter,
  UsersRound,
} from "lucide-react";
import { useId, useState, useTransition, type FormEvent } from "react";
import { Link, useRouter } from "@/i18n/navigation";
import { decideBudget, requestBudget } from "@/lib/actions/workforce";
import { formatDate, formatNumber } from "@/lib/format";
import { monthlyRial, payrollEstimate } from "@/lib/payroll";
import {
  exactToman,
  plansHref,
  shifts,
  shiftName,
  type StaffingFilters,
  type StaffingProject,
  type StaffingReport,
  type StaffingRow,
} from "@/lib/workforce";
import { ProjectSelect } from "./project-select";
import styles from "./workforce.module.css";

function copy(fa: boolean) {
  const locale = fa ? "fa" : "en";
  return {
    t: (en: string, ir: string) => (fa ? ir : en),
    n: (value: number) => formatNumber(value, locale),
    date: (value: string) => formatDate(value, locale, true),
    amount: (value: number) => exactToman(value, locale),
  };
}

export function BudgetTotals({
  fa,
  seats,
  salary,
  benefits,
}: {
  fa: boolean;
  seats: number;
  salary: number;
  benefits: number;
}) {
  const { t, n, amount } = copy(fa);
  const [annual, showAnnual] = useState(false);
  const months = annual ? 12 : 1;
  const base = salary * months * seats;
  const extra = benefits * months * seats;
  return (
    <div className={styles.money}>
      <div className={styles.period} role="group" aria-label={t("Budget period", "دوره بودجه")}>
        {[false, true].map((year) => (
          <button
            key={String(year)}
            type="button"
            aria-pressed={year === annual}
            onClick={() => showAnnual(year)}
          >
            {year ? t("Annual", "سالانه") : t("Monthly", "ماهانه")}
          </button>
        ))}
      </div>
      <p>
        {n(seats)} {t("seats", "نفر")} × {n(months)}{" "}
        {annual ? t("months", "ماه") : t("month", "ماه")}
      </p>
      <dl>
        <div>
          <dt>{t("Base salary", "حقوق پایه")}</dt>
          <dd>{amount(base)}</dd>
        </div>
        <div>
          <dt>{t("Benefits", "مزایا")}</dt>
          <dd>{amount(extra)}</dd>
        </div>
        <div className={styles.total}>
          <dt>{t("Total", "جمع")}</dt>
          <dd>
            <output aria-live="polite">{amount(base + extra)}</output>
          </dd>
        </div>
      </dl>
      <p>
        {t("Per person each month", "هر نفر در ماه")} · {amount(salary)}{" "}
        {t("salary plus", "حقوق و")} {amount(benefits)} {t("benefits", "مزایا")}
      </p>
      <p>
        {t(
          "IRR · 1 toman equals 10 rials. Excludes taxes and other costs.",
          "IRR · هر تومان ۱۰ ریال است. مالیات و هزینه‌های دیگر لحاظ نشده‌اند.",
        )}
      </p>
    </div>
  );
}

function ProposalForm({
  fa,
  project,
  approver,
  today,
  branches,
}: {
  fa: boolean;
  project: StaffingProject;
  approver: string;
  today: string;
  branches: string[];
}) {
  const { t, n } = copy(fa);
  const router = useRouter();
  const [wage, setWage] = useState(project.salary ? String(project.salary / 10) : "");
  const [extras, setExtras] = useState("0");
  const [error, setError] = useState(0);
  const [saving, start] = useTransition();
  const salary = monthlyRial(wage),
    benefits = monthlyRial(extras);
  const valid =
    !!salary && benefits !== null && !!payrollEstimate(wage, extras, project.seats, true);
  const id = useId();
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!valid || saving || !salary || benefits === null) return;
    const form = new FormData(event.currentTarget);
    const value = (name: string) => String(form.get(name) ?? "").trim();
    const shift = shifts.find((item) => item === value("shift"));
    if (!shift || !value("branch") || !value("assumptions")) {
      setError(422);
      return;
    }
    setError(0);
    start(async () => {
      try {
        const result = await requestBudget(project.id, project.version, {
          branch: value("branch"),
          shift,
          effective_from: value("effective_from"),
          salary_rial: salary,
          benefits_rial: benefits,
          assumptions: value("assumptions"),
        });
        if (!result.ok) {
          setError(result.problem.status ?? 500);
          return;
        }
        router.replace("/workforce?mode=pending&hire_id=" + encodeURIComponent(project.id));
      } catch {
        setError(500);
      }
    });
  }
  return (
    <form onSubmit={submit} className={styles.request} data-staffing-request>
      <fieldset disabled={saving}>
        <div className={styles.fields}>
          <label>
            {t("Branch", "شعبه")}
            <input list={id} name="branch" autoComplete="off" maxLength={100} dir="auto" required />
            <datalist id={id}>
              {branches.map((place) => (
                <option value={place} key={place} />
              ))}
            </datalist>
          </label>
          <label>
            {t("Shift", "شیفت")}
            <select name="shift">
              {shifts.map((shift) => (
                <option key={shift} value={shift}>
                  {shiftName(shift, fa)}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Effective from", "تاریخ شروع")}
            <input type="date" name="effective_from" min={today} defaultValue={today} required />
          </label>
        </div>
        <div className={styles.fields}>
          <label>
            {t("Monthly salary · toman", "حقوق ماهانه · تومان")}
            <input
              name="salary"
              dir="auto"
              required
              inputMode="decimal"
              maxLength={17}
              value={wage}
              onChange={(e) => setWage(e.target.value)}
            />
          </label>
          <label>
            {t("Monthly benefits · toman", "مزایای ماهانه · تومان")}
            <input
              name="benefits"
              dir="auto"
              required
              inputMode="decimal"
              maxLength={17}
              value={extras}
              onChange={(e) => setExtras(e.target.value)}
            />
          </label>
        </div>
        {wage && !valid ? (
          <p role="alert">
            {t(
              "Enter a positive salary and non-negative benefits with at most one decimal. Check the annual total.",
              "حقوق مثبت و مزایای صفر یا بیشتر را با حداکثر یک رقم اعشار وارد و جمع سالانه را بررسی کنید.",
            )}
          </p>
        ) : null}
        <label>
          {t("Assumptions", "فرض‌های محاسبه")}
          <textarea
            name="assumptions"
            rows={3}
            required
            maxLength={600}
            dir="auto"
            placeholder={t(
              "Which allowances, hours or seasonal changes did you include?",
              "ساعت کاری، کمک‌هزینه‌ها یا تغییرات فصلی را توضیح دهید.",
            )}
          />
        </label>
      </fieldset>
      <section className={styles.summary}>
        <h3>
          {t("Cost for all seats", "هزینه کل ظرفیت")} · {n(project.seats)}
        </h3>
        {valid ? (
          <BudgetTotals seats={project.seats} fa={fa} salary={salary} benefits={benefits} />
        ) : (
          <p>
            {t(
              "Enter monthly pay for one person to see the full cost.",
              "برای مشاهده هزینه کل، حقوق ماهانه یک نفر را وارد کنید.",
            )}
          </p>
        )}
        <p>
          {t("Approver", "تأییدکننده")} · <bdi>{approver}</bdi>
        </p>
        <p>
          {t(
            "Approving replaces this project's allocation from the effective date. The ad and candidate decisions stay unchanged.",
            "با تأیید، تخصیص این پروژه از تاریخ شروع جایگزین می‌شود. آگهی و تصمیم‌های استخدام تغییر نمی‌کنند.",
          )}
        </p>
        {error ? (
          <p role="alert">
            {error === 409
              ? t(
                  "A proposal is pending or the project is closed.",
                  "پیشنهاد در انتظار تأیید است یا پروژه بسته شده است.",
                )
              : error === 412
                ? t(
                    "The project changed. Reload and check its seats.",
                    "پروژه تغییر کرده است. صفحه را تازه و ظرفیت را بررسی کنید.",
                  )
                : error === 422
                  ? t(
                      "Check the date, branch and assumptions.",
                      "تاریخ، شعبه و فرض‌ها را بررسی کنید.",
                    )
                  : t(
                      "We could not save this request. Check pending budgets before retrying.",
                      "درخواست ذخیره نشد. پیش از تلاش دوباره بودجه‌های در انتظار را بررسی کنید.",
                    )}{" "}
            <Link href="/workforce?mode=pending">{t("Check pending", "بررسی درخواست‌ها")}</Link>
          </p>
        ) : null}
        <button type="submit" disabled={saving || !valid} className={styles.primary}>
          {saving ? t("Saving…", "در حال ثبت…") : t("Request approval", "درخواست تأیید")}
        </button>
      </section>
    </form>
  );
}

export function BudgetBuilder({
  fa,
  projects,
  selected,
  today,
  branches,
  approver,
}: {
  fa: boolean;
  projects: StaffingProject[];
  selected: string | null;
  today: string;
  branches: string[];
  approver: string;
}) {
  const { t } = copy(fa);
  const [choice, setChoice] = useState(selected ?? projects[0]?.id);
  const project = projects.find((p) => p.id === choice);
  if (!projects.length)
    return (
      <p>
        {t("A staffing budget needs an open project.", "برای ثبت بودجه یک پروژه باز لازم است.")}{" "}
        <Link className="underline" href="/hires/new">
          {t("Start a hire", "ساخت پروژه")}
        </Link>
      </p>
    );
  return (
    <section className={styles.board}>
      <h2>{t("Choose a hiring project", "انتخاب پروژه استخدام")}</h2>
      <ProjectSelect
        fa={fa}
        label={t("Hiring project", "پروژه استخدام")}
        value={project?.id ?? ""}
        choose={setChoice}
        items={projects.map((p) => ({
          value: p.id,
          label: [p.title || t("Untitled role", "بدون عنوان"), p.city, p.manager]
            .filter(Boolean)
            .join(" · "),
        }))}
      />
      {project ? (
        <ProposalForm
          key={project.id}
          project={project}
          fa={fa}
          today={today}
          branches={branches}
          approver={approver}
        />
      ) : (
        <p role="alert">
          {t("The chosen project is no longer available.", "پروژه انتخاب‌شده در دسترس نیست.")}{" "}
          <Link href="/workforce?mode=new">{t("Reset project", "انتخاب دوباره")}</Link>
        </p>
      )}
    </section>
  );
}

function OwnerDecision({ fa, row }: { fa: boolean; row: StaffingRow }) {
  const { t } = copy(fa);
  const [note, setNote] = useState("");
  const [confirm, setConfirm] = useState<"approve" | "reject" | null>(null);
  const [error, setError] = useState(false);
  const [saving, start] = useTransition();
  const router = useRouter();
  function decide() {
    if (!confirm || saving) return;
    const decision = confirm;
    setError(false);
    start(async () => {
      try {
        const result = await decideBudget(row.budget.id, decision, note.trim());
        if (!result.ok) {
          setError(true);
          return;
        }
        router.replace("/workforce?mode=history&hire_id=" + encodeURIComponent(row.budget.hire_id));
      } catch {
        setError(true);
      }
    });
  }
  return (
    <div className={styles.review}>
      {!row.can_approve ? (
        <p role="alert">
          <CircleAlert size={16} aria-hidden />
          {t(
            "The project or approver changed. Reject and request a fresh budget.",
            "پروژه یا تأییدکننده تغییر کرده است. بودجه را رد و درخواست جدیدی ثبت کنید.",
          )}
        </p>
      ) : null}
      <label>
        {t("Decision note (optional)", "یادداشت تصمیم (اختیاری)")}
        <textarea
          rows={2}
          maxLength={400}
          disabled={saving}
          dir="auto"
          value={note}
          onChange={(e) => setNote(e.target.value)}
        />
      </label>
      {error ? (
        <p role="alert">
          {t(
            "Could not confirm this decision. Check the latest status before retrying.",
            "تصمیم تأیید نشد. پیش از تلاش دوباره وضعیت را بررسی کنید.",
          )}{" "}
          <Link href="/workforce?mode=history">{t("History", "سابقه")}</Link>
        </p>
      ) : null}
      <div className={styles.controls}>
        {confirm ? (
          <>
            <button type="button" className={styles.primary} disabled={saving} onClick={decide}>
              {confirm === "approve"
                ? t("Confirm approval", "تأیید نهایی")
                : t("Confirm rejection", "رد نهایی")}
            </button>
            <button type="button" disabled={saving} onClick={() => setConfirm(null)}>
              {t("Cancel", "لغو")}
            </button>
          </>
        ) : (
          <>
            <button
              type="button"
              className={styles.primary}
              disabled={!row.can_approve}
              onClick={() => setConfirm("approve")}
            >
              <Check size={16} aria-hidden />
              {t("Approve", "تأیید")}
            </button>
            <button type="button" onClick={() => setConfirm("reject")}>
              {t("Reject", "رد")}
            </button>
          </>
        )}
      </div>
    </div>
  );
}
function StaffingCard({
  fa,
  row,
  report,
}: {
  fa: boolean;
  row: StaffingRow;
  report: StaffingReport;
}) {
  const { t, date, n } = copy(fa);
  const budget = row.budget;
  const id = useId();
  const coverage = report.mode === "coverage";
  const [show, setShow] = useState<"seats" | "people" | null>(coverage ? null : "seats");
  const gap = budget.seats - row.hires.length;
  const status =
    budget.status === "approved"
      ? t("Approved", "تأیید شده")
      : budget.status === "pending"
        ? t("Pending", "در انتظار")
        : t("Rejected", "رد شده");
  return (
    <article className={styles.plan} data-plan={budget.status}>
      <header>
        <div>
          <h3>
            <Link href={"/hires/" + budget.hire_id}>
              <BriefcaseBusiness size={17} aria-hidden />
              <bdi>{budget.role_title || t("Untitled role", "بدون عنوان")}</bdi>{" "}
              <ArrowUpRight size={15} aria-hidden />
            </Link>
          </h3>
          <p>
            <bdi>{budget.branch}</bdi> · {shiftName(budget.shift, fa)} · {t("From", "از")}{" "}
            {date(budget.effective_from)}
          </p>
        </div>
        {coverage ? (
          <div className={styles.controls}>
            <button
              aria-controls={id}
              aria-expanded={show === "seats"}
              onClick={() => setShow(show === "seats" ? null : "seats")}
            >
              <ChevronsUpDown size={15} aria-hidden />
              {t("Approved seats", "ظرفیت مصوب")} · {n(budget.seats)}
            </button>
            <button
              aria-controls={id}
              aria-expanded={show === "people"}
              onClick={() => setShow(show === "people" ? null : "people")}
            >
              <UsersRound size={15} aria-hidden />
              {t("Active hires", "نیروی فعال")} · {n(row.hires.length)}
            </button>
            <strong>
              {n(Math.abs(gap))} {gap < 0 ? t("over target", "مازاد") : t("unfilled", "خالی")}
            </strong>
          </div>
        ) : (
          <strong>
            {status} · {n(budget.seats)} {t("seats", "نفر")}
          </strong>
        )}
      </header>
      <div id={id} hidden={!show}>
        {show === "people" ? (
          row.hires.length ? (
            <ul className={styles.staff}>
              {row.hires.map((person) => (
                <li key={person.candidate_id}>
                  <Link href={"/candidates/" + person.candidate_id}>
                    <bdi>{person.name || person.candidate_id.slice(-6)}</bdi>
                    <ArrowUpRight size={15} aria-hidden />
                  </Link>
                  <span>{date(person.starts)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p>
              {t("No hires have started by this date.", "تا این تاریخ کسی شروع به کار نکرده است.")}
            </p>
          )
        ) : null}
        {show === "seats" ? (
          <div className={styles.decision}>
            <BudgetTotals
              fa={fa}
              seats={budget.seats}
              salary={budget.salary_rial}
              benefits={budget.benefits_rial}
            />
            <div className={styles.notes}>
              <h4>{t("Assumptions", "فرض‌های محاسبه")}</h4>
              <p dir="auto">{budget.assumptions}</p>
              <p>
                {t("Requested by", "درخواست‌کننده")} · <bdi>{budget.requester_name}</bdi> ·{" "}
                {date(budget.created_at)}
              </p>
              <p>
                {t("Approver", "تأییدکننده")} · <bdi>{budget.approver_name}</bdi>
                {budget.decided_at ? " · " + date(budget.decided_at) : null}
              </p>
              {budget.decision_note ? <p dir="auto">{budget.decision_note}</p> : null}
              {report.mode === "pending" && report.is_approver ? (
                <OwnerDecision row={row} fa={fa} />
              ) : null}
              {coverage ? (
                <Link href={"/workforce?mode=history&hire_id=" + budget.hire_id}>
                  {t("Budget history", "سابقه بودجه")}
                </Link>
              ) : null}
              {report.mode === "history" && budget.status === "approved" ? (
                <Link
                  href={
                    "/workforce?mode=coverage&as_of=" +
                    (budget.effective_from > report.today ? budget.effective_from : report.today) +
                    "&hire_id=" +
                    budget.hire_id
                  }
                >
                  {t("View coverage", "بررسی ظرفیت")}
                </Link>
              ) : null}
              {report.mode === "history" && budget.status === "pending" ? (
                <Link href={"/workforce?mode=pending&hire_id=" + budget.hire_id}>
                  {t("View request", "بررسی درخواست")}
                </Link>
              ) : null}
            </div>
          </div>
        ) : null}
      </div>
    </article>
  );
}

export function Workforce({
  fa,
  report,
  filters,
}: {
  fa: boolean;
  report: StaffingReport;
  filters: StaffingFilters;
}) {
  const { t, n, date } = copy(fa);
  const coverage = report.mode === "coverage";
  const filtered = !!(filters.shift || filters.branch || filters.hire_id || filters.as_of);
  return (
    <section className={styles.board}>
      <form method="get" action={fa ? "/fa/workforce" : "/workforce"} className={styles.filters}>
        <input type="hidden" name="mode" value={report.mode} />
        {filters.hire_id ? <input type="hidden" name="hire_id" value={filters.hire_id} /> : null}
        <label>
          {t("Branch", "شعبه")}
          <select name="branch" defaultValue={filters.branch ?? ""}>
            <option value="">{t("All branches", "همه شعبه‌ها")}</option>
            {report.branches.map((branch) => (
              <option key={branch} value={branch}>
                {branch}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("Shift", "شیفت")}
          <select name="shift" defaultValue={filters.shift ?? ""}>
            <option value="">{t("All shifts", "همه شیفت‌ها")}</option>
            {shifts.map((shift) => (
              <option key={shift} value={shift}>
                {shiftName(shift, fa)}
              </option>
            ))}
          </select>
        </label>
        {coverage ? (
          <label>
            {t("Staffing date", "تاریخ بررسی")}
            <input type="date" name="as_of" defaultValue={report.as_of} />
          </label>
        ) : null}
        <div className={styles.controls}>
          <button type="submit" className={styles.primary}>
            <Filter size={16} aria-hidden />
            {t("Apply", "اعمال")}
          </button>
          {filtered ? (
            <Link href={"/workforce?mode=" + report.mode}>{t("Reset", "پاک‌کردن")}</Link>
          ) : null}
        </div>
      </form>
      {filters.hire_id ? (
        <p>
          {t("Showing one project", "نمایش یک پروژه")} · <bdi>{filters.hire_id.slice(-6)}</bdi>{" "}
          <Link href={"/workforce?mode=" + report.mode}>
            {t("Show all projects", "همه پروژه‌ها")}
          </Link>
        </p>
      ) : null}
      {coverage ? (
        <>
          <dl className={styles.stats}>
            <div>
              <dt>{t("Approved seats", "ظرفیت مصوب")}</dt>
              <dd>{n(report.approved_seats)}</dd>
            </div>
            <div>
              <dt>{t("Active hires", "نیروی فعال")}</dt>
              <dd>{n(report.active_hires)}</dd>
            </div>
            <div>
              <dt>{t("Unfilled seats", "ظرفیت خالی")}</dt>
              <dd>{n(report.shortfall)}</dd>
            </div>
          </dl>
          <p>
            {date(report.as_of)} ·{" "}
            {t(
              "Only approved projects count. Active hires have a current hiring decision and a start date on or before this day. If no start date was recorded, the decision date applies.",
              "فقط پروژه‌های مصوب محاسبه می‌شوند. نیروی فعال تصمیم استخدام معتبر دارد و تا این روز شروع به کار کرده است. اگر تاریخ شروع ثبت نشده باشد، تاریخ تصمیم ملاک است.",
            )}
          </p>
        </>
      ) : null}
      <h2>
        {coverage
          ? t("Projects by shift", "پروژه‌ها بر اساس شیفت")
          : report.mode === "history"
            ? t("Budget history", "سابقه بودجه")
            : t("Budgets awaiting approval", "بودجه‌های در انتظار تأیید")}{" "}
        · {n(report.total)}
      </h2>
      <div>
        {report.items.map((row) => (
          <StaffingCard key={row.budget.id} row={row} fa={fa} report={report} />
        ))}
      </div>
      {!report.total ? (
        <p role="status">
          {filtered
            ? t("No budgets match these filters.", "بودجه‌ای مطابق این فیلترها نیست.")
            : coverage
              ? t(
                  "No approved budgets are in effect for this date.",
                  "در این تاریخ بودجه مصوبی فعال نیست.",
                )
              : t("No budgets in this view.", "در این نما بودجه‌ای نیست.")}{" "}
          <Link href="/workforce?mode=new">{t("Create a budget", "ایجاد بودجه")}</Link>
        </p>
      ) : null}
      {report.pages > 1 ? (
        <nav className={styles.controls} aria-label={t("Results pages", "صفحه‌های نتایج")}>
          {report.page > 1 ? (
            <Link href={plansHref(filters, report.page - 1)}>{t("Previous", "قبلی")}</Link>
          ) : null}
          <span>
            {n(report.page)} / {n(report.pages)}
          </span>
          {report.page < report.pages ? (
            <Link href={plansHref(filters, report.page + 1)}>{t("Next", "بعدی")}</Link>
          ) : null}
        </nav>
      ) : null}
    </section>
  );
}
