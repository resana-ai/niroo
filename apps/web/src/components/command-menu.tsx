"use client";

import { CommandPalette, type PaletteLink } from "@/components/command-palette";
import { useRouter } from "@/i18n/navigation";

/** The ⌘K menu for the signed-in app: jump to a page and, on the Resana Hire Stack, ask Copilot. */
export function CommandMenu({
  url,
  locale,
  links,
}: {
  url: string | null;
  locale: string;
  links: PaletteLink[];
}) {
  const router = useRouter();
  return (
    <CommandPalette
      url={url}
      product="niroo"
      locale={locale}
      links={links}
      onNavigate={(href) => router.push(href)}
    />
  );
}
