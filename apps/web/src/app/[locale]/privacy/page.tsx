import { PageTitle } from "@resana/ui/page-art";
import { Archive, Clock, Eye, ShieldCheck, Trash2, UserRound } from "lucide-react";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { PublicFrame } from "@/components/public-frame";

// Each part says what Niroo's code does: consent, retention job, talent pool, a candidate's own page.
const PARTS = [
  ["kept", Archive],
  ["seen", Eye],
  ["assistant", UserRound],
  ["time", Clock],
  ["rights", Trash2],
  ["safe", ShieldCheck],
] as const;

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("privacyPage");
  return { title: t("title") };
}

export default async function PrivacyPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("privacyPage");
  return (
    <PublicFrame>
      <div className="mx-auto flex max-w-2xl flex-col gap-5 pt-6">
        <header>
          <PageTitle className="text-2xl font-bold" device="shield">
            {t("title")}
          </PageTitle>
          <p className="mt-2 leading-8 text-muted">{t("body")}</p>
        </header>
        {PARTS.map(([key, Icon]) => (
          <section key={key} className="rounded-card border border-line bg-surface p-5">
            <h2 className="flex items-center gap-2 font-bold">
              <Icon className="size-5 text-muted" aria-hidden />
              {t(`${key}.title`)}
            </h2>
            <p className="mt-2 text-sm leading-7 text-muted">{t(`${key}.body`)}</p>
          </section>
        ))}
      </div>
    </PublicFrame>
  );
}
