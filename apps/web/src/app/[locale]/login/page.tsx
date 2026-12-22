import { PlatformIcon } from "@resana/ui/platform-icon";
import { PageTitle } from "@resana/ui/page-art";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { redirect } from "next/navigation";
import { Wordmark } from "@/components/brand";
import { LoginForm } from "@/components/login-form";
import { LocaleSwitch } from "@/components/locale-switch";
import { ThemeToggle } from "@/components/theme-toggle";
import { env } from "@/lib/env";
import { safeReturnTo } from "@/lib/return-to";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("login");
  return { title: t("title") };
}

export default async function LoginPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ flow?: string; error?: string; next?: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const { flow, error, next } = await searchParams;
  const signIn = `/auth/login?${new URLSearchParams({ next: safeReturnTo(next), locale })}`;
  if (!flow && !error) redirect(signIn);
  const t = await getTranslations("login");
  return (
    <div className="relative grid min-h-dvh place-items-center px-4 py-10">
      <div className="absolute top-4 end-4 flex items-center">
        <LocaleSwitch locale={locale} />
        <ThemeToggle />
      </div>
      <div className="w-full max-w-md animate-pop">
        <div className="mb-8 flex flex-col items-center gap-3 text-center">
          <Wordmark size={40} />
          <PageTitle className="text-2xl font-bold" device="lock" center>
            {t("title")}
          </PageTitle>
          <p className="text-muted">{t("subtitle")}</p>
        </div>
        {flow ? (
          <LoginForm
            flow={flow}
            identity={env.identityPublicUrl}
            logos={{
              bale: <PlatformIcon name="bale" size={28} />,
              telegram: <PlatformIcon name="telegram" size={28} />,
            }}
          />
        ) : (
          <div role="alert" className="grid gap-4 rounded-xl border border-line p-5 text-center">
            <p>{t("failed")}</p>
            <a
              className="inline-flex min-h-11 items-center justify-center font-semibold underline underline-offset-4"
              referrerPolicy="no-referrer"
              href={signIn}
            >
              {t("again")}
            </a>
          </div>
        )}
        <p className="mt-6 text-center text-xs leading-6 text-muted">{t("terms")}</p>
      </div>
    </div>
  );
}
