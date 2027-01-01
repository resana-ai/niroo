import { NirooMark } from "@resana/ui/product-icon";
import Link from "next/link";
import { useLocale, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { ThemeToggle } from "@/components/theme-toggle";
import { LocaleSwitch } from "@/components/locale-switch";
import "@/styles/views.css";

export function PublicFrame({ children, report }: { children: ReactNode; report?: string }) {
  const t = useTranslations("public");
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="mx-auto flex w-full max-w-3xl items-center gap-2 px-4 py-4 sm:px-6">
        <Link href="/" className="inline-flex items-center gap-2 text-sm font-bold">
          <NirooMark size={26} />
          {t("brand")}
        </Link>
        <div className="ms-auto flex items-center gap-1">
          <LocaleSwitch locale={useLocale()} />
          <ThemeToggle />
        </div>
      </header>
      <main className="mx-auto w-full max-w-3xl flex-1 px-4 pb-16 sm:px-6">{children}</main>
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-3xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-xs text-muted sm:px-6">
          <span>{t("footer")}</span>
          <Link
            href={report ? `/report?code=${report}` : "/report"}
            className="font-semibold hover:text-fg"
          >
            {t("report")}
          </Link>
        </div>
      </footer>
    </div>
  );
}
