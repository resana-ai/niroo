import { PanelHeader } from "@/components/hiring-scene";
import { EmptyState } from "@resana/ui/empty-state";
import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { IntakeChat } from "@/components/intake-chat";
import { PageHeader } from "@/components/page-header";
import { Editable } from "@/components/read-only";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("intake");
  return { title: t("title") };
}

export default async function NewHirePage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const t = await getTranslations("intake");
  return (
    <>
      <PanelHeader compact initial={0} review="shafaf_salary">
        <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("description")} />
      </PanelHeader>
      <Editable
        fallback={<EmptyState art="plane" title={t("viewerTitle")} description={t("viewerBody")} />}
      >
        <IntakeChat />
      </Editable>
    </>
  );
}
