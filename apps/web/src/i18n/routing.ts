import { defineRouting } from "next-intl/routing";

export const routing = defineRouting({
  locales: ["en", "fa"],
  defaultLocale: "en",
  localePrefix: "as-needed",
  localeCookie: { name: "niroo_locale", maxAge: 31536000 },
});

export type Locale = (typeof routing.locales)[number];
