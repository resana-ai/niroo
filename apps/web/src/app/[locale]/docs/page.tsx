import { BookOpen } from "lucide-react";
import { setRequestLocale } from "next-intl/server";
import { LocaleSwitch } from "@/components/locale-switch";
import { ThemeToggle } from "@/components/theme-toggle";
import GuideArt from "@/components/guide-art";
import { ProductGuide } from "@/components/product-guide";
import "@/styles/views.css";
import styles from "@/components/hiring-scene.module.css";

const content = {
  fa: [
    "راهنمای نیرو",
    "اول کسب‌وکار را انتخاب کنید. صاحب کسب‌وکار تصمیم می‌گیرد و اعضایی که فقط اجازهٔ مشاهده دارند روند کار را پیگیری می‌کنند.",
    [
      "شرح شغل",
      "استخدام جدیدی بسازید. محل کار، ساعات، وظایف و در صورت امکان بازهٔ حقوق را وارد کنید. به سؤال‌های تکمیلی پاسخ دهید تا پیش‌نویس آماده شود.",
      "/hires/new",
    ],
    [
      "تأیید آگهی",
      "در بخش تأییدها پیش‌نویس را باز کنید. پیش از انتشار، شرایط و مبلغ حقوق را بررسی کنید و ببینید قرار است چه کسانی پیام بگیرند.",
      "/approvals",
    ],
    [
      "بررسی فهرست منتخب",
      "پاسخ‌های افراد را با وظایف شغل مقایسه کنید و برای مصاحبه تصمیم بگیرید. استخدام یا رد درخواست را یک نفر از تیم باید تأیید کند.",
      "/hires",
    ],
    [
      "پیگیری فعالیت‌ها",
      "در بخش فعالیت‌ها ببینید کدام مرحله به توجه شما نیاز دارد. اگر دستیار در دسترس نبود، مستقیماً صفحهٔ استخدام را باز کنید.",
      "/activity",
    ],
    [
      "بررسی کمبود نیرو",
      "تاریخ، شعبه و شیفت را انتخاب کنید. آخرین برنامه مصوب هر پروژه اعمال می‌شود. با انتخاب ظرفیت مصوب، بودجه و با انتخاب نیروی فعال، پرونده هر استخدام را ببینید. تاریخ شروع یا در نبود آن تاریخ تصمیم ملاک است.",
      "/workforce",
    ],
    [
      "تأیید بودجه",
      "صاحب کسب‌وکار یا مسئول پروژه می‌تواند برای کل ظرفیت یک پروژه بودجه ثبت کند. حقوق و مزایا را ماهانه برای هر نفر و به تومان وارد کنید و فرض‌ها را توضیح دهید. فقط صاحب کسب‌وکار می‌تواند درخواست را تأیید یا رد کند. این تصمیم آگهی را تغییر نمی‌دهد.",
      "/workforce?mode=pending",
    ],
  ],
  en: [
    "Niroo guide",
    "Choose your business before you start. Owners can make decisions. People with view-only access can follow progress. You can run a hire entirely in Niroo.",
    [
      "Describe the role",
      "Start a new hire with the work location, hours and responsibilities. Include a pay range if you have one. Answer any follow-up questions so the assistant can prepare a draft.",
      "/hires/new",
    ],
    [
      "Approve the ad",
      "Read the draft in Approvals. Correct inaccurate requirements, pay or hours before approving publication. Check who will receive any proposed outreach.",
      "/approvals",
    ],
    [
      "Read the shortlist",
      "Open the hire and inspect each shortlisted person’s answers. Compare evidence against the actual duties before choosing whom to invite. A person must confirm a hire or rejection.",
      "/hires",
    ],
    [
      "Check activity",
      "Use Activity to trace work on the hire and see what still needs attention. If the assistant is unavailable, open the hire directly to check the underlying records.",
      "/activity",
    ],
    [
      "Find staffing shortfalls",
      "Filter by date, branch and shift. Each project uses its latest effective approval. Open Approved seats to review its budget or Active hires to inspect the records. Hiring decisions without a start date count from the day of the decision.",
      "/workforce",
    ],
    [
      "Review staffing budgets",
      "Owners and project delegates can propose a budget covering every seat in a project. Enter monthly pay and benefits per person in toman and describe the assumptions. Only the owner can approve or reject a request. A decision leaves the ad unchanged.",
      "/workforce?mode=pending",
    ],
  ],
} as const;

export default async function Guide({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const fa = locale === "fa";
  const prefix = fa ? "/fa" : "";
  const [title, intro, ...sections] = content[fa ? "fa" : "en"];
  return (
    <main id="main" className={styles.page}>
      <div className={styles.wrap}>
        <header className={styles.nav}>
          <a href={prefix + "/"} className={styles.brand}>
            <BookOpen aria-hidden />
            {fa ? "نیرو" : "Niroo"}
          </a>
          <LocaleSwitch locale={locale} />
          <ThemeToggle />
        </header>
        <ProductGuide title={title} intro={intro} sections={sections} fa={fa} prefix={prefix} />
        <GuideArt locale={fa ? "fa" : "en"} />
      </div>
    </main>
  );
}
