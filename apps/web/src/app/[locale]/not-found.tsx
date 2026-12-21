import { PageTitle } from "@resana/ui/page-art";
import { NirooMark } from "@resana/ui/product-icon";
import Link from "next/link";
import { useTranslations } from "next-intl";

export default function NotFound() {
  const t = useTranslations("chrome");
  return (
    <main className="grid min-h-dvh place-items-center px-4">
      <div className="flex max-w-sm flex-col items-center gap-4 text-center">
        <NirooMark size={56} />
        <PageTitle className="text-2xl font-bold" device="search" center>
          {t("notFoundTitle")}
        </PageTitle>
        <p className="text-muted">{t("notFoundBody")}</p>
        <Link
          href="/"
          className="inline-flex h-11 items-center rounded-control bg-flow px-5 font-semibold text-white"
        >
          {t("home")}
        </Link>
      </div>
    </main>
  );
}
