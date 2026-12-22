"use client";

import { cx } from "@resana/ui/cx";
import { useTranslations } from "next-intl";
import { Link, usePathname } from "@/i18n/navigation";

export function HireTabs({ hireId, shortlistReady }: { hireId: string; shortlistReady: boolean }) {
  const t = useTranslations("hire.tabs");
  const pathname = usePathname();
  const base = `/hires/${hireId}`;
  const tabs = [
    { href: base, key: "overview" },
    { href: `${base}/ad`, key: "ad" },
    { href: `${base}/candidates`, key: "candidates" },
    { href: `${base}/shortlist`, key: "shortlist" },
    { href: `${base}/interviews`, key: "interviews" },
  ] as const;
  return (
    <nav
      aria-label={t("label")}
      className="grid grid-cols-6 gap-x-1 gap-y-0.5 border-b border-line sm:flex sm:flex-wrap"
    >
      {tabs.map((tab) => {
        const active = pathname === tab.href;
        return (
          <Link
            key={tab.key}
            href={tab.href}
            aria-current={active ? "page" : undefined}
            className={cx(
              "relative inline-flex min-h-11 min-w-0 items-center justify-center text-sm font-semibold transition-colors sm:px-3.5 sm:text-[15px]",
              tab.key === "interviews" || tab.key === "shortlist" ? "col-span-3" : "col-span-2",
              active ? "text-fg" : "text-muted hover:text-fg",
            )}
          >
            {t(tab.key)}
            {tab.key === "shortlist" && shortlistReady ? (
              <span
                className="ms-1.5 inline-block size-2 rounded-full bg-flow align-middle"
                aria-hidden
              />
            ) : null}
            {active ? (
              <span className="absolute inset-x-2 bottom-0 h-0.5 rounded-full bg-flow" />
            ) : null}
          </Link>
        );
      })}
    </nav>
  );
}
