"use client";

import { createContext, type ReactNode, useContext } from "react";

export interface ChromeText {
  theme: Record<"system" | "light" | "dark", string>;
  copy: string;
  copied: string;
  errorTitle: string;
  errorBody: string;
  retry: string;
  home: string;
}

const ChromeContext = createContext<ChromeText | null>(null);

export function ChromeProvider({ value, children }: { value: ChromeText; children: ReactNode }) {
  return <ChromeContext value={value}>{children}</ChromeContext>;
}

export function useChrome(): ChromeText {
  const value = useContext(ChromeContext);
  if (!value) throw new Error("ChromeProvider is missing");
  return value;
}
