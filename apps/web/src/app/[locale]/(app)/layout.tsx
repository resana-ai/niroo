import { setRequestLocale } from "next-intl/server";
import type { ReactNode } from "react";
import { AppFrame } from "@/components/app-frame";
import "@resana/ui/refine.css";
import "@/styles/workspace.css";
import "@/styles/command.css";

export default async function AppLayout({
  children,
  params,
}: {
  children: ReactNode;
  params: Promise<{ locale: string }>;
}) {
  const { locale } = await params;
  setRequestLocale(locale);
  return <AppFrame>{children}</AppFrame>;
}
