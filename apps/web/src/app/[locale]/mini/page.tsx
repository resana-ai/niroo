import type { Metadata } from "next";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { MiniLaunch } from "@/components/mini-launch";
import { PublicFrame } from "@/components/public-frame";

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("mini");
  return { title: t("title"), robots: { index: false, follow: false }, referrer: "no-referrer" };
}

export default async function MiniPage({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  return (
    <PublicFrame>
      <MiniLaunch />
    </PublicFrame>
  );
}
