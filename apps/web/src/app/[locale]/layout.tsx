import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import { notFound } from "next/navigation";
import { cookies, headers } from "next/headers";
import { hasLocale } from "next-intl";
import { getTranslations, setRequestLocale } from "next-intl/server";
import type { ReactNode } from "react";
import { ChromeProvider } from "@/components/chrome";
import { Providers } from "@/components/providers";
import { routing } from "@/i18n/routing";
import { THEME_COOKIE, themeScript } from "@/lib/theme";
import "@/styles/globals.css";

const vazirmatnArabic = localFont({
  src: "../../fonts/vazirmatn-arabic.woff2",
  weight: "100 900",
  variable: "--font-vazirmatn-arabic",
  display: "swap",
  preload: false,
  adjustFontFallback: false,
  declarations: [
    {
      prop: "unicode-range",
      value:
        "U+0600-06FF, U+0750-077F, U+0870-088E, U+0890-0891, U+0897-08E1, U+08E3-08FF, U+200C-200E, U+2010-2011, U+204F, U+2E41, U+FB50-FDFF, U+FE70-FE74, U+FE76-FEFC",
    },
  ],
});

const vazirmatnLatin = localFont({
  src: "../../fonts/vazirmatn-latin.woff2",
  weight: "100 900",
  variable: "--font-vazirmatn-latin",
  display: "swap",
  preload: false,
  declarations: [
    {
      prop: "unicode-range",
      value:
        "U+0020-007E, U+00A0, U+00B7, U+00D7, U+2013-2014, U+2018-2019, U+201C-201D, U+2022, U+2026, U+20AC, U+2122, U+2190-2193, U+2212",
    },
  ],
});

const vazirmatnLatin1 = localFont({
  src: "../../fonts/vazirmatn-latin-1.woff2",
  weight: "100 900",
  variable: "--font-vazirmatn-latin-1",
  display: "swap",
  preload: false,
  adjustFontFallback: false,
  declarations: [
    {
      prop: "unicode-range",
      value:
        "U+00A1-00B6, U+00B8-00D6, U+00D8-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-2012, U+2015-2017, U+201A-201B, U+201E-2021, U+2023-2025, U+2027-206F, U+2215, U+FEFF, U+FFFD",
    },
  ],
});

const soraExt = localFont({
  src: "../../fonts/sora-latin-ext.woff2",
  weight: "100 800",
  variable: "--font-sora-ext",
  display: "swap",
  preload: false,
  adjustFontFallback: false,
  declarations: [
    {
      prop: "unicode-range",
      value:
        "U+0100-02BA, U+02BD-02C5, U+02C7-02CC, U+02CE-02D7, U+02DD-02FF, U+1D00-1DBF, U+1E00-1E9F, U+1EF2-1EFF, U+2020, U+20A0-20AB, U+20AD-20C0, U+2113, U+2C60-2C7F, U+A720-A7FF",
    },
  ],
});

const sora = localFont({
  src: "../../fonts/sora-latin.woff2",
  weight: "100 800",
  variable: "--font-sora",
  display: "swap",
  // The heading and first paragraph use this subset, including Latin text in mixed pages.
  preload: true,
  declarations: [
    {
      prop: "unicode-range",
      value:
        "U+0020-007E, U+00A0, U+00B7, U+00D7, U+2013-2014, U+2018-2019, U+201C-201D, U+2022, U+2026, U+20AC, U+2122, U+2190-2193, U+2212",
    },
  ],
});

const sora1 = localFont({
  src: "../../fonts/sora-latin-1.woff2",
  weight: "100 800",
  variable: "--font-sora-1",
  display: "swap",
  preload: false,
  adjustFontFallback: false,
  declarations: [
    {
      prop: "unicode-range",
      value:
        "U+00A1-00B6, U+00B8-00D6, U+00D8-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, U+0308, U+0329, U+2000-2012, U+2015-2017, U+201A-201B, U+201E-2021, U+2023-2025, U+2027-206F, U+2215, U+FEFF, U+FFFD",
    },
  ],
});

async function chromeText() {
  const text = await getTranslations("chrome");
  return {
    theme: {
      system: text("theme", { theme: text("themes.system") }),
      light: text("theme", { theme: text("themes.light") }),
      dark: text("theme", { theme: text("themes.dark") }),
    },
    copy: text("copy"),
    copied: text("copied"),
    errorTitle: text("errorTitle"),
    errorBody: text("errorBody"),
    retry: text("retry"),
    home: text("home"),
  };
}

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ locale: string }>;
}): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: "meta" });
  return {
    title: { default: t("title"), template: `%s · ${t("brand")}` },
    description: t("description"),
    applicationName: t("brand"),
    icons: { icon: "/icon.svg", apple: "/apple-touch-icon.png" },
    manifest: "/manifest.webmanifest",
  };
}

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f6f4ef" },
    { media: "(prefers-color-scheme: dark)", color: "#0b1020" },
  ],
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
};

export default async function LocaleLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  const stored = (await cookies()).get(THEME_COOKIE)?.value;
  const nonce = (await headers()).get("x-nonce") ?? undefined;
  const theme = stored === "light" ? "light" : "dark";
  return (
    <html
      lang={locale}
      dir={locale === "fa" ? "rtl" : "ltr"}
      className={`${vazirmatnArabic.variable} ${vazirmatnLatin.variable} ${vazirmatnLatin1.variable} ${soraExt.variable} ${sora.variable} ${sora1.variable}`}
      data-theme={theme}
      suppressHydrationWarning
    >
      <head>
        {locale === "fa" && (
          <link
            rel="preload"
            as="font"
            type="font/woff2"
            href="/fonts/Estedad.woff2"
            crossOrigin="anonymous"
          />
        )}
        <script nonce={nonce} dangerouslySetInnerHTML={{ __html: themeScript() }} />
      </head>
      <body className="min-h-dvh bg-bg font-sans text-fg antialiased">
        <ChromeProvider value={await chromeText()}>
          <Providers>{children}</Providers>
        </ChromeProvider>
      </body>
    </html>
  );
}
