import { PageTitle } from "@resana/ui/page-art";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { PublicFrame } from "@/components/public-frame";
import { ReportForm } from "@/components/report-form";
import { copy } from "@/lib/copy";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("report");
  return { title: t("title"), robots: { index: false } };
}

export default async function ReportPage({
  params,
  searchParams,
}: {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ code?: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  const { code } = await searchParams;
  const t = await getTranslations("report");
  return (
    <PublicFrame>
      <div className="mx-auto flex max-w-xl flex-col gap-5 pt-6">
        <header>
          <PageTitle className="text-2xl font-bold" device="shield">
            {t("title")}
          </PageTitle>
          <p className="mt-2 leading-8 text-muted">{t("body")}</p>
        </header>
        <ReportForm
          initialCode={code && /^[A-Za-z0-9_-]{3,40}$/.test(code) ? code : ""}
          text={(await copy()).report}
        />
      </div>
    </PublicFrame>
  );
}
