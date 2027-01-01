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
      className={sora.variable}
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
