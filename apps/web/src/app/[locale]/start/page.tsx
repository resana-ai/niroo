import { PlatformIcon } from "@resana/ui/platform-icon";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { Wordmark } from "@/components/brand";
import { Onboarding } from "@/components/onboarding";
import { ThemeToggle } from "@/components/theme-toggle";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/errors";
import { getSession } from "@/lib/auth";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("start");
  return { title: t("title") };
}

export default async function StartPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const session = await getSession();
  if (!session) {
    const next = (await headers()).get("x-resana-return-to") || "/start";
    redirect(`/auth/login?${new URLSearchParams({ next, locale })}`);
  }
  const me = unwrap(await (await api({ business: null })).GET("/v1/me"));
  return (
    <div className="min-h-dvh">
      <header className="mx-auto flex max-w-3xl items-center px-4 py-5">
        <Wordmark />
        <div className="ms-auto flex items-center">
          <ThemeToggle />
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 pb-16">
        <Onboarding
          hasBusiness={me.businesses.length > 0}
          name={me.user.name ?? session.name}
          logos={{
            bale: <PlatformIcon name="bale" size={30} />,
            telegram: <PlatformIcon name="telegram" size={30} />,
          }}
        />
      </main>
    </div>
  );
}
