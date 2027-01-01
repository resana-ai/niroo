import { ResanaMark } from "@resana/ui/product-icon";
import { ArrowLeft, ArrowUpRight, Inbox, Store } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { Suspense } from "react";
import { Wordmark } from "@/components/brand";
import GuideArt from "@/components/guide-art";
import { Station } from "@/components/hiring-art";
import { HiringScene } from "@/components/landing-scene";
import { LocaleSwitch } from "@/components/locale-switch";
import { ThemeToggle } from "@/components/theme-toggle";
import styles from "./hiring-scene.module.css";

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

export function Landing() {
  const t = useTranslations("landing");
  const locale = useLocale();
  const fa = locale === "fa";
  const story = stories[fa ? "fa" : "en"];
  const market = process.env.RESANA_DISCOVERY_URL;
  const kadr = process.env.KADR_WEB_URL;
  const fori = process.env.FORI_WEB_URL;
  const login = fa ? "/auth/login?locale=fa" : "/auth/login?locale=en";
  const cta = (
    <a href={login}>
      {t("start")}
      <ArrowLeft aria-hidden className="ltr:rotate-180" />
    </a>
  );
  return (
    <div className="min-h-dvh">
      <HiringScene
        locale={locale}
        market={market}
        brand={<Wordmark size={44} />}
        controls={
          <>
            <a href={login}>{t("signIn")}</a>
            <LocaleSwitch locale={locale} />
            <ThemeToggle />
          </>
        }
        cta={cta}
      >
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
        <GuideArt locale={locale} />
        <section className={styles.network} id="network">
          <h2>{fa ? "یک حساب برای محصولات رسانا" : "One account for Resana Hire"}</h2>
          <p>
            {fa
              ? "با همان حساب سازمانی بین ابزارهای فعال تیم جابه‌جا شوید. کادر برای بررسی گروهی رزومه‌ها، فوری برای استخدام شعبه‌ها و نیرو برای استخدام از راه گفت‌وگو طراحی شده‌اند. دسترسی به هر محصول را مدیر سازمان مشخص می‌کند."
              : "Use your organization account to open the tools your team has enabled. Kadr brings interviewers together, Fori coordinates shifts across branches and Niroo guides a small business through a hire. Your organization controls access to each product."}
          </p>
          <nav>
            {kadr && (
              <a href={kadr}>
                <Inbox aria-hidden />
                {fa ? "کادر" : "Kadr"}
                <ArrowUpRight size={16} aria-hidden />
              </a>
            )}
            {fori && (
              <a href={fori}>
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
      </HiringScene>

      <Suspense>
        <footer className="border-t border-line">
          <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 py-8 text-sm text-muted sm:flex-row sm:px-6">
            <span className="inline-flex items-center gap-2">
              <ResanaMark size={20} />
              {t("footer")}
            </span>
            <a href={locale === "fa" ? "/fa/report" : "/report"} className="hover:text-fg">
              {t("report")}
            </a>
          </div>
        </footer>
      </Suspense>
    </div>
  );
}
