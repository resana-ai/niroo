import { ResanaMark } from "@resana/ui/product-icon";
import { ArrowLeft } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { Suspense } from "react";
import { Wordmark } from "@/components/brand";
import GuideArt from "@/components/guide-art";
import { HiringScene } from "@/components/hiring-scene";
import { LocaleSwitch } from "@/components/locale-switch";
import { ThemeToggle } from "@/components/theme-toggle";

export function Landing() {
  const t = useTranslations("landing");
  const locale = useLocale();
  return (
    <div className="min-h-dvh">
      <HiringScene
        resources={<GuideArt locale={locale} />}
        locale={locale}
        market={process.env.RESANA_DISCOVERY_URL}
        companionUrls={[process.env.KADR_WEB_URL, process.env.FORI_WEB_URL]}
        brand={<Wordmark size={44} />}
        controls={
          <>
            <a href={locale === "fa" ? "/auth/login?locale=fa" : "/auth/login?locale=en"}>
              {t("signIn")}
            </a>
            <LocaleSwitch locale={locale} />
            <ThemeToggle />
          </>
        }
        cta={
          <a href={locale === "fa" ? "/auth/login?locale=fa" : "/auth/login?locale=en"}>
            {t("start")}
            <ArrowLeft aria-hidden className="ltr:rotate-180" />
          </a>
        }
      />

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
