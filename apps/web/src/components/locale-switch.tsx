"use client";

import { Languages } from "lucide-react";

export function LocaleSwitch({ locale }: { locale: string }) {
  const next = locale === "fa" ? "en" : "fa";
  const code = next === "fa" ? "FA" : "EN";
  const label = next === "fa" ? "نمایش به فارسی" : "Switch to English";
  return (
    <button
      type="button"
      title={label}
      aria-label={code + " · " + label}
      lang={next}
      className="inline-flex min-h-11 min-w-11 items-center gap-1.5 justify-center rounded-control text-sm font-semibold text-muted hover:bg-fg/5 hover:text-fg"
      onClick={() => {
        // Preserve the current filters, selected tab and hash, even on a private page.
        const target = new URL(window.location.href);
        const path = target.pathname.replace(/^\/(fa|en)(?=\/|$)/, "") || "/";
        target.pathname = next === "fa" ? (path === "/" ? "/fa" : "/fa" + path) : path;
        document.cookie = `niroo_locale=${next}; Path=/; SameSite=Lax; Max-Age=31536000`;
        window.location.assign(target);
      }}
    >
      <Languages size={17} aria-hidden />
      <span dir="ltr">{code}</span>
    </button>
  );
}
